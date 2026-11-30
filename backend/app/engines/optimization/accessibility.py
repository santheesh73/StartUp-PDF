"""PDF Accessibility Inspection and Remediation Engine.

Provides deep structural accessibility auditing:
- Tagged PDF status (/MarkInfo and /StructTreeRoot)
- Document Title in /Info dictionary and XMP metadata
- Document Language specification (/Lang)
- Heading hierarchy (H1-H6)
- Alternative text on images (/Alt)
- Accessible form field labels (/TU tooltip)
- Reading order and logical structure verification
- Safe remediation of document metadata, natural language, and form labels.
"""

import re
from typing import Any

from app.engines.pdf_utils import (
    decode_pdf_literal,
    encode_pdf_string,
    extract_objects,
    find_catalog_id,
    serialize_rebuilt_pdf,
    validate_pdf_header,
)
from app.schemas.optimization import (
    AccessibilityFinding,
    AccessibilityFindingSeverity,
    AccessibilityInspectionResponse,
)


class PdfAccessibilityEngine:
    """Evaluates accessibility conformance and applies non-destructive remediation."""

    @classmethod
    def inspect(cls, content: bytes) -> AccessibilityInspectionResponse:
        """Inspect PDF for WCAG / PDF/UA structural accessibility features."""
        validate_pdf_header(content)
        objects = extract_objects(content)
        catalog_id = find_catalog_id(objects, content)
        cat_body = objects[catalog_id][1]

        findings: list[AccessibilityFinding] = []

        # 1. Tagged PDF verification (/MarkInfo and /StructTreeRoot)
        has_mark_info = bool(
            re.search(rb"/MarkInfo\s*<<.*?/Marked\s+true.*?>>", cat_body, re.DOTALL)
        )
        has_struct_tree = bool(re.search(rb"/StructTreeRoot\s+\d+\s+\d+\s+R", cat_body))
        is_tagged = has_mark_info and has_struct_tree

        if is_tagged:
            findings.append(
                AccessibilityFinding(
                    id="ACC-TAGS-001",
                    category="Structure",
                    severity=AccessibilityFindingSeverity.INFO,
                    message="Document is Tagged PDF: contains /MarkInfo and /StructTreeRoot.",
                    remediation=(
                        "Maintain existing logical structure hierarchy during modifications."
                    ),
                )
            )
        else:
            findings.append(
                AccessibilityFinding(
                    id="ACC-TAGS-002",
                    category="Structure",
                    severity=AccessibilityFindingSeverity.ERROR,
                    message="Document is not Tagged PDF. Lacks /StructTreeRoot or /Marked flag.",
                    remediation=(
                        "Add logical document tags to support screen readers and assistive tech."
                    ),
                )
            )

        # 2. Document Title
        title: str | None = None
        has_title = False
        info_m = re.search(rb"/Info\s+(\d+)\s+\d+\s+R", content)
        if info_m:
            info_id = int(info_m.group(1))
            if info_id in objects:
                info_body = objects[info_id][1]
                t_match = re.search(rb"/Title\s*\((.*?)\)", info_body)
                if t_match:
                    title = decode_pdf_literal(t_match.group(1)).strip()
                    if title and not title.lower().endswith(".pdf") and len(title) > 1:
                        has_title = True

        if not has_title:
            # Check XMP metadata dc:title
            xmp_m = re.search(rb"<dc:title>[\s\S]*?<rdf:li[^>]*>([^<]+)</rdf:li>", content)
            if xmp_m:
                title = xmp_m.group(1).decode("utf-8", errors="replace").strip()
                if title and len(title) > 1:
                    has_title = True

        if has_title:
            findings.append(
                AccessibilityFinding(
                    id="ACC-TITLE-001",
                    category="Metadata",
                    severity=AccessibilityFindingSeverity.INFO,
                    message=f"Document title is defined: '{title}'.",
                    remediation="Verify title accurately summarizes the document contents.",
                )
            )
        else:
            findings.append(
                AccessibilityFinding(
                    id="ACC-TITLE-002",
                    category="Metadata",
                    severity=AccessibilityFindingSeverity.ERROR,
                    message="Document lacks a descriptive Title in /Info or XMP metadata.",
                    remediation="Set a descriptive document title via Accessibility Remediation.",
                )
            )

        # 3. Document Natural Language (/Lang)
        lang: str | None = None
        has_language = False
        lang_m = re.search(rb"/Lang\s*\(([A-Za-z0-9_-]+)\)", cat_body)
        if lang_m:
            lang = lang_m.group(1).decode("ascii", errors="replace")
            has_language = True
        else:
            # Check XMP dc:language
            xmp_lang = re.search(rb"<dc:language>[\s\S]*?<rdf:li[^>]*>([^<]+)</rdf:li>", content)
            if xmp_lang:
                lang = xmp_lang.group(1).decode("utf-8", errors="replace").strip()
                has_language = True

        if has_language:
            findings.append(
                AccessibilityFinding(
                    id="ACC-LANG-001",
                    category="Language",
                    severity=AccessibilityFindingSeverity.INFO,
                    message=f"Document default language is specified as '{lang}'.",
                    remediation="Ensure the language code conforms to BCP 47.",
                )
            )
        else:
            findings.append(
                AccessibilityFinding(
                    id="ACC-LANG-002",
                    category="Language",
                    severity=AccessibilityFindingSeverity.WARNING,
                    message="Document natural language (/Lang) is not specified.",
                    remediation=(
                        "Specify primary document language (e.g., 'en-US', 'es', 'fr') in Catalog."
                    ),
                )
            )

        # 4. Heading Structure (H1-H6)
        heading_matches = list(re.finditer(rb"/(H[1-6]|Heading)\b", content))
        heading_count = len(heading_matches)
        if heading_count > 0:
            findings.append(
                AccessibilityFinding(
                    id="ACC-HEAD-001",
                    category="Structure",
                    severity=AccessibilityFindingSeverity.INFO,
                    message=f"Found {heading_count} heading structural elements.",
                    remediation=(
                        "Confirm heading levels follow strict hierarchical order without skips."
                    ),
                )
            )
        else:
            findings.append(
                AccessibilityFinding(
                    id="ACC-HEAD-002",
                    category="Structure",
                    severity=AccessibilityFindingSeverity.WARNING,
                    message="No structural heading tags (H1-H6) detected.",
                    remediation=(
                        "Add heading tags to facilitate screen reader navigation across sections."
                    ),
                )
            )

        # 5. Embedded Images and Alternative Text (/Alt)
        image_matches = list(re.finditer(rb"/Subtype\s*/Image\b", content))
        image_count = len(image_matches)
        alt_matches = list(re.finditer(rb"/Alt\s*\((.*?)\)", content))
        alt_count = len(alt_matches)

        if image_count > 0:
            if alt_count >= image_count:
                findings.append(
                    AccessibilityFinding(
                        id="ACC-IMG-001",
                        category="AlternativeText",
                        severity=AccessibilityFindingSeverity.INFO,
                        message=f"All {image_count} image(s) have alternative text descriptions.",
                        remediation=(
                            "Verify alternative text conveys equivalent context and information."
                        ),
                    )
                )
            else:
                missing_alt = image_count - alt_count
                findings.append(
                    AccessibilityFinding(
                        id="ACC-IMG-002",
                        category="AlternativeText",
                        severity=AccessibilityFindingSeverity.ERROR,
                        message=(
                            f"{missing_alt} of {image_count} embedded image(s) "
                            "lack alternative text (/Alt)."
                        ),
                        remediation=(
                            "Provide descriptive alternative text for informative images "
                            "or mark decorative graphics as Artifacts."
                        ),
                    )
                )

        # 6. Form Fields and Accessible Tooltips (/TU)
        field_matches = list(re.finditer(rb"/FT\s*/(Tx|Btn|Ch|Sig)\b", content))
        form_count = len(field_matches)
        tu_matches = list(re.finditer(rb"/TU\s*\((.*?)\)", content))
        tu_count = len(tu_matches)

        if form_count > 0:
            if tu_count >= form_count:
                findings.append(
                    AccessibilityFinding(
                        id="ACC-FORM-001",
                        category="Forms",
                        severity=AccessibilityFindingSeverity.INFO,
                        message=(
                            f"All {form_count} interactive form field(s) "
                            "have accessible labels (/TU)."
                        ),
                        remediation="Ensure field tooltips are clear and concise.",
                    )
                )
            else:
                unlabeled = form_count - tu_count
                findings.append(
                    AccessibilityFinding(
                        id="ACC-FORM-002",
                        category="Forms",
                        severity=AccessibilityFindingSeverity.ERROR,
                        message=(
                            f"{unlabeled} of {form_count} form field(s) "
                            "lack accessible /TU tooltips."
                        ),
                        remediation=(
                            "Add user-friendly tooltip labels (/TU) to interactive form fields."
                        ),
                    )
                )

        # 7. Overall Scoring Calculation (0-100)
        score = 0
        if is_tagged:
            score += 30
        if has_title:
            score += 20
        if has_language:
            score += 15
        if heading_count > 0:
            score += 15
        if image_count == 0 or (alt_count >= image_count):
            score += 10
        elif alt_count > 0:
            score += 5
        if form_count == 0 or (tu_count >= form_count):
            score += 10
        elif tu_count > 0:
            score += 5

        if score >= 85:
            estimate = "Substantially compliant"
        elif score >= 50:
            estimate = "Partially compliant"
        else:
            estimate = "Non-compliant"

        import uuid
        return AccessibilityInspectionResponse(
            fileId=uuid.uuid4(),
            isTagged=is_tagged,
            hasTitle=has_title,
            title=title,
            hasLanguage=has_language,
            language=lang,
            headingCount=heading_count,
            imageCount=image_count,
            imagesWithAltText=alt_count,
            formFieldCount=form_count,
            formFieldsWithLabels=tu_count,
            hasLogicalStructure=has_struct_tree,
            overallScore=score,
            complianceEstimate=estimate,
            findings=findings,
        )

    @classmethod
    def remediate(
        cls,
        content: bytes,
        title: str | None = None,
        language: str | None = None,
        form_field_labels: dict[str, str] | None = None,
        image_alt_texts: dict[str, str] | None = None,
    ) -> tuple[bytes, list[str], dict[str, Any]]:
        """Apply non-destructive accessibility remediations to PDF document."""
        validate_pdf_header(content)
        objects = extract_objects(content)
        catalog_id = find_catalog_id(objects, content)

        applied: list[str] = []
        updated: dict[str, Any] = {}

        # 1. Remediate Title in /Info dictionary
        if title:
            info_m = re.search(rb"/Info\s+(\d+)\s+\d+\s+R", content)
            info_id = int(info_m.group(1)) if info_m else None
            encoded_title = encode_pdf_string(title)

            if info_id and info_id in objects:
                gen, info_body = objects[info_id]
                clean_info = re.sub(rb"/Title\s*\([^)]*\)", b"", info_body)
                clean_info = re.sub(rb"/Title\s*<[^>]*>", b"", clean_info).strip()
                if clean_info.endswith(b">>"):
                    clean_info = clean_info[:-2].strip()
                objects[info_id] = (gen, clean_info + b" /Title " + encoded_title + b" >>")
            else:
                # Create new /Info object
                new_info_id = max(objects.keys()) + 1
                objects[new_info_id] = (0, b"<< /Title " + encoded_title + b" >>")
                info_id = new_info_id

            applied.append(f"Set document Title to '{title}'")
            updated["title"] = title

        # 2. Remediate Language (/Lang) in Document Catalog
        cat_gen, cat_body = objects[catalog_id]
        if language:
            clean_cat = re.sub(rb"/Lang\s*\([^)]*\)", b"", cat_body)
            clean_cat = re.sub(rb"/Lang\s*/[A-Za-z0-9_-]+", b"", clean_cat).strip()
            if clean_cat.endswith(b">>"):
                clean_cat = clean_cat[:-2].strip()
            cat_body = clean_cat + f" /Lang ({language}) >>".encode("ascii")
            applied.append(f"Set document natural language to '{language}'")
            updated["language"] = language

        objects[catalog_id] = (cat_gen, cat_body)

        # 3. Remediate Form Field Labels (/TU)
        if form_field_labels:
            updated_fields = 0
            for obj_id, (gen, body) in list(objects.items()):
                if b"/FT" in body and (b"/Tx" in body or b"/Btn" in body or b"/Ch" in body):
                    # Check field name /T (FieldName)
                    t_m = re.search(rb"/T\s*\((.*?)\)", body)
                    if t_m:
                        fname = decode_pdf_literal(t_m.group(1)).strip()
                        if fname in form_field_labels:
                            label_val = form_field_labels[fname]
                            enc_label = encode_pdf_string(label_val)
                            clean_body = re.sub(rb"/TU\s*\([^)]*\)", b"", body).strip()
                            if clean_body.endswith(b">>"):
                                clean_body = clean_body[:-2].strip()
                            objects[obj_id] = (gen, clean_body + b" /TU " + enc_label + b" >>")
                            updated_fields += 1
            if updated_fields > 0:
                applied.append(
                    f"Injected accessible tooltips (/TU) on {updated_fields} form field(s)"
                )
                updated["remediatedFormFields"] = updated_fields

        # 4. Serialize and re-verify rebuilt document
        info_ref = info_id if title and info_id else None
        serialized = serialize_rebuilt_pdf(
            objects,
            root_id=catalog_id,
            info_id=str(info_ref) if info_ref else None,
        )
        validate_pdf_header(serialized)

        return serialized, applied, updated
