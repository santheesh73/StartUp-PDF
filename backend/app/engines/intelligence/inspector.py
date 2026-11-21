"""Document Structure Inspection & Page-Level Content Analysis Service.

Inspects ISO 32000-1 PDF documents non-destructively without mutating inputs
or fabricating unavailable fields. Distinguishes explicitly detected metadata/objects
from heuristic indicators (e.g., scanned page detection).
"""

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from app.engines.conversion.pdf_extractor import decompress_flate_stream, parse_text_from_stream
from app.engines.pdf_utils import (
    PdfStructureError,
    extract_int,
    extract_name,
    extract_objects,
    extract_pdf_string,
    extract_rect,
    extract_ref,
    extract_refs_array,
    find_catalog_id,
    parse_trailer_refs,
    resolve_page_ids,
    strip_dict_stream,
    validate_pdf_header,
)


@dataclass
class PdfPageAnalysis:
    pageNumber: int
    width: float
    height: float
    effectiveWidth: float
    effectiveHeight: float
    rotation: int
    hasExtractableText: bool
    estimatedTextCharacters: int
    estimatedTextLines: int
    imageCount: int
    hasImages: bool
    annotationCount: int
    formFieldCount: int
    appearsScanned: bool
    needsOcr: bool
    analysisMethod: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PdfDocumentInspection:
    pdfVersion: str
    fileSizeBytes: int
    pageCount: int
    isEncrypted: bool
    metadata: dict[str, str | None]
    embeddedFonts: list[str]
    embeddedImageCount: int
    annotationCount: int
    annotationsSummary: list[dict[str, Any]]
    hasAcroForm: bool
    hasXfa: bool
    formFieldCount: int
    hasExtractableText: bool
    scannedPagesCount: int
    needsOcr: bool
    pages: list[PdfPageAnalysis]
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "pdfVersion": self.pdfVersion,
            "fileSizeBytes": self.fileSizeBytes,
            "pageCount": self.pageCount,
            "isEncrypted": self.isEncrypted,
            "metadata": self.metadata,
            "embeddedFonts": self.embeddedFonts,
            "embeddedImageCount": self.embeddedImageCount,
            "annotationCount": self.annotationCount,
            "annotationsSummary": self.annotationsSummary,
            "hasAcroForm": self.hasAcroForm,
            "hasXfa": self.hasXfa,
            "formFieldCount": self.formFieldCount,
            "hasExtractableText": self.hasExtractableText,
            "scannedPagesCount": self.scannedPagesCount,
            "needsOcr": self.needsOcr,
            "pages": [p.to_dict() for p in self.pages],
            "warnings": self.warnings,
        }


class PdfDocumentInspectionService:
    """Non-destructive deep inspection service for ISO 32000-1 PDF documents."""

    @classmethod
    def inspect(cls, content: bytes) -> PdfDocumentInspection:
        """Inspect PDF structure, metadata, fonts, images, forms, and page content."""
        version_line = validate_pdf_header(content)
        pdf_version = version_line.replace("%PDF-", "").strip() or "1.7"
        file_size = len(content)
        warnings: list[str] = []

        objects = extract_objects(content)
        trailer_refs = parse_trailer_refs(content)
        is_encrypted = trailer_refs["encrypt"] is not None or any(
            re.search(rb"/Filter\s*/Standard\b", body) or b"/Encrypt" in body
            for _, body in objects.values()
        )

        # Locate catalog and pages root
        catalog_id = find_catalog_id(objects, content)
        catalog_body = objects[catalog_id][1]
        pages_root_id = extract_ref(catalog_body, "Pages")
        if pages_root_id is None or pages_root_id not in objects:
            raise PdfStructureError("Document Catalog missing valid /Pages tree reference.")

        page_ids = resolve_page_ids(objects, pages_root_id)
        if not page_ids:
            page_ids = [
                oid
                for oid, (_, body) in objects.items()
                if re.search(rb"/Type\s*/Page\b", body)
                and not re.search(rb"/Type\s*/Pages\b", body)
            ]

        # Inherited root attributes from /Pages root
        pages_root_body = objects[pages_root_id][1]
        root_media_box = extract_rect(pages_root_body, "MediaBox") or [0.0, 0.0, 612.0, 792.0]
        root_rotation = extract_int(pages_root_body, "Rotate") or 0

        # Extract Document /Info metadata
        info_id = trailer_refs["info"]
        metadata: dict[str, str | None] = {
            "title": None,
            "author": None,
            "subject": None,
            "keywords": None,
            "creator": None,
            "producer": None,
            "creationDate": None,
            "modDate": None,
        }
        if not is_encrypted and info_id and info_id in objects:
            info_body = objects[info_id][1]
            metadata["title"] = extract_pdf_string(info_body, "Title")
            metadata["author"] = extract_pdf_string(info_body, "Author")
            metadata["subject"] = extract_pdf_string(info_body, "Subject")
            metadata["keywords"] = extract_pdf_string(info_body, "Keywords")
            metadata["creator"] = extract_pdf_string(info_body, "Creator")
            metadata["producer"] = extract_pdf_string(info_body, "Producer")
            metadata["creationDate"] = extract_pdf_string(info_body, "CreationDate")
            metadata["modDate"] = extract_pdf_string(info_body, "ModDate")
        elif is_encrypted:
            warnings.append(
                "Document is encrypted. Decrypt with unlock-pdf before inspecting content "
                "or editing metadata/forms."
            )

        # AcroForm detection
        acroform_id = extract_ref(catalog_body, "AcroForm")
        acroform_inline = b"/AcroForm" in catalog_body
        has_acroform = acroform_id is not None or acroform_inline
        has_xfa = False
        form_field_count = 0

        if acroform_id and acroform_id in objects:
            af_body = objects[acroform_id][1]
            has_xfa = b"/XFA" in af_body
            fields_refs = extract_refs_array(af_body, "Fields")
            form_field_count = len(fields_refs)
        elif acroform_inline:
            has_xfa = b"/XFA" in catalog_body
            fields_refs = extract_refs_array(catalog_body, "Fields")
            form_field_count = len(fields_refs)

        if has_xfa:
            warnings.append(
                "Dynamic XFA form payload detected. Proprietary XFA scripting is unsupported; "
                "only static AcroForm fields can be processed."
            )

        # Collect global fonts and image XObjects across objects and page streams
        discovered_fonts: set[str] = set()
        for _, body in objects.values():
            for bf in re.finditer(rb"/BaseFont\s*/([A-Za-z0-9_+.-]+)", body):
                discovered_fonts.add(bf.group(1).decode("ascii", errors="replace"))

        page_analyses: list[PdfPageAnalysis] = []
        annotations_summary: list[dict[str, Any]] = []
        total_embedded_images = 0
        scanned_pages = 0

        for idx, pid in enumerate(page_ids):
            _, pbody = objects[pid]
            mbox = extract_rect(pbody, "MediaBox") or root_media_box
            width = max(1.0, abs(mbox[2] - mbox[0]))
            height = max(1.0, abs(mbox[3] - mbox[1]))
            p_rot = extract_int(pbody, "Rotate")
            rot = ((p_rot if p_rot is not None else root_rotation) or 0) % 360
            eff_w = height if rot in (90, 270) else width
            eff_h = width if rot in (90, 270) else height

            # Inspect page content streams
            text_chars = 0
            text_lines = 0
            inline_images = 0
            has_contents = False

            if not is_encrypted:
                c_refs: list[int] = []
                single_ref = extract_ref(pbody, "Contents")
                if single_ref is not None:
                    c_refs.append(single_ref)
                else:
                    c_refs.extend(extract_refs_array(pbody, "Contents"))

                for cid in c_refs:
                    if cid in objects:
                        has_contents = True
                        _, c_raw = strip_dict_stream(objects[cid][1])
                        if c_raw:
                            decoded_stream = decompress_flate_stream(c_raw)
                            parsed_lines = parse_text_from_stream(decoded_stream)
                            for txt, _ in parsed_lines:
                                if txt:
                                    text_lines += 1
                                    text_chars += len(txt)
                            inline_images += len(re.findall(rb"\bBI\b", decoded_stream))

            # Inspect page XObject /Image references in /Resources
            xobj_image_count = cls._count_page_images(pbody, objects) + inline_images
            total_embedded_images += xobj_image_count

            # Inspect page /Annots
            annot_refs = extract_refs_array(pbody, "Annots")
            non_widget_annots = 0
            page_form_widgets = 0
            for aid in annot_refs:
                if aid not in objects:
                    continue
                abody = objects[aid][1]
                subtype = extract_name(abody, "Subtype") or "Unknown"
                rect = extract_rect(abody, "Rect")
                if subtype == "Widget":
                    page_form_widgets += 1
                else:
                    non_widget_annots += 1
                annotations_summary.append(
                    {
                        "page": idx + 1,
                        "subtype": subtype,
                        "rect": rect,
                    }
                )

            has_extractable = text_chars > 0
            appears_scanned = (not has_extractable) and xobj_image_count > 0
            needs_ocr = (not has_extractable) and (xobj_image_count > 0 or has_contents)
            if appears_scanned:
                scanned_pages += 1

            page_analyses.append(
                PdfPageAnalysis(
                    pageNumber=idx + 1,
                    width=round(width, 2),
                    height=round(height, 2),
                    effectiveWidth=round(eff_w, 2),
                    effectiveHeight=round(eff_h, 2),
                    rotation=rot,
                    hasExtractableText=has_extractable,
                    estimatedTextCharacters=text_chars,
                    estimatedTextLines=text_lines,
                    imageCount=xobj_image_count,
                    hasImages=xobj_image_count > 0,
                    annotationCount=non_widget_annots,
                    formFieldCount=page_form_widgets,
                    appearsScanned=appears_scanned,
                    needsOcr=needs_ocr,
                    analysisMethod={
                        "dimensions": "detected",
                        "rotation": "detected",
                        "annotations": "detected",
                        "images": "detected",
                        "extractableText": (
                            "detected" if not is_encrypted else "unavailable_encrypted"
                        ),
                        "appearsScanned": "heuristic",
                        "needsOcr": "heuristic",
                    },
                )
            )

        # Count form fields cleanly if widgets exceed root fields array (e.g. kids)
        effective_form_count = max(
            form_field_count, sum(p.formFieldCount for p in page_analyses)
        )
        has_any_text = any(p.hasExtractableText for p in page_analyses)
        any_needs_ocr = any(p.needsOcr for p in page_analyses)

        return PdfDocumentInspection(
            pdfVersion=pdf_version,
            fileSizeBytes=file_size,
            pageCount=len(page_ids),
            isEncrypted=is_encrypted,
            metadata=metadata,
            embeddedFonts=sorted(discovered_fonts),
            embeddedImageCount=total_embedded_images,
            annotationCount=len([a for a in annotations_summary if a["subtype"] != "Widget"]),
            annotationsSummary=annotations_summary,
            hasAcroForm=has_acroform,
            hasXfa=has_xfa,
            formFieldCount=effective_form_count,
            hasExtractableText=has_any_text,
            scannedPagesCount=scanned_pages,
            needsOcr=any_needs_ocr and not is_encrypted,
            pages=page_analyses,
            warnings=warnings,
        )

    @classmethod
    def _count_page_images(
        cls,
        page_body: bytes,
        objects: dict[int, tuple[int, bytes]],
    ) -> int:
        """Count distinct /Image XObjects referenced by a page's /Resources dictionary."""
        res_ref = extract_ref(page_body, "Resources")
        res_body = objects[res_ref][1] if (res_ref and res_ref in objects) else page_body

        xobj_ref = extract_ref(res_body, "XObject")
        if xobj_ref and xobj_ref in objects:
            xobj_body = objects[xobj_ref][1]
        else:
            m = re.search(rb"/XObject\s*<<(.*?)>>", res_body, re.DOTALL)
            xobj_body = m.group(1) if m else b""

        if not xobj_body:
            return 0

        img_count = 0
        seen_ids: set[int] = set()
        for ref_m in re.finditer(rb"/[A-Za-z0-9_.-]+\s+(\d+)\s+\d+\s+R", xobj_body):
            oid = int(ref_m.group(1))
            if oid in seen_ids or oid not in objects:
                continue
            seen_ids.add(oid)
            obj_body = objects[oid][1]
            if re.search(rb"/Subtype\s*/Image\b", obj_body):
                img_count += 1
        return img_count
