"""Reading facts about a PDF without changing it."""

from dataclasses import asdict, dataclass, field
from typing import Any

import pikepdf
from pikepdf import Array, Dictionary, Name, Pdf

from app.engines.pdf.document import open_document
from app.engines.pdf.find import decode
from app.engines.pdf.images import Renderer
from app.engines.pdf.pages import rotation, visible_box, visual_size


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
    """Reads structure, information, fonts, images, forms and text of a document."""

    @classmethod
    def inspect(cls, content: bytes) -> PdfDocumentInspection:
        with (
            open_document(content, allow_encrypted=True, allow_damaged=True) as pdf,
            Renderer(content) as renderer,
        ):
            fonts: set[str] = set()
            annotations: list[dict[str, Any]] = []
            pages = []
            for index, page in enumerate(pdf.pages):
                images = _walk_resources(page.resources, fonts, set())
                widgets = comments = 0
                annots = page.obj.get("/Annots")
                for annot in annots if isinstance(annots, Array) else []:
                    if not isinstance(annot, Dictionary):
                        continue
                    subtype = str(annot.get("/Subtype", "/Unknown"))[1:]
                    rect = annot.get("/Rect")
                    box = [float(v) for v in rect] if isinstance(rect, Array) else None
                    annotations.append({"page": index + 1, "subtype": subtype, "rect": box})
                    widgets += subtype == "Widget"
                    comments += subtype != "Widget"
                text = renderer.text(index)
                characters = len("".join(text.split()))
                x0, y0, x1, y1 = visible_box(page)
                width, height = visual_size(page)
                pages.append(PdfPageAnalysis(
                    pageNumber=index + 1,
                    width=round(x1 - x0, 2),
                    height=round(y1 - y0, 2),
                    effectiveWidth=round(width, 2),
                    effectiveHeight=round(height, 2),
                    rotation=rotation(page),
                    hasExtractableText=characters > 0,
                    estimatedTextCharacters=characters,
                    estimatedTextLines=len([x for x in text.splitlines() if x.strip()]),
                    imageCount=images,
                    hasImages=images > 0,
                    annotationCount=comments,
                    formFieldCount=widgets,
                    appearsScanned=not characters and images > 0,
                    needsOcr=not characters and images > 0,
                    analysisMethod={"appearsScanned": "heuristic", "needsOcr": "heuristic"},
                ))
            form: Any = pdf.Root.get("/AcroForm")
            has_form = isinstance(form, Dictionary)
            scanned = sum(p.appearsScanned for p in pages)
            warnings = []
            if pdf.get_warnings():
                warnings.append("The file is damaged. Repair it first.")
            if has_form and "/XFA" in form:
                warnings.append("The form uses XFA, which is not supported.")
            return PdfDocumentInspection(
                pdfVersion=pdf.pdf_version,
                fileSizeBytes=len(content),
                pageCount=len(pages),
                isEncrypted=pdf.is_encrypted,
                metadata=document_information(pdf),
                embeddedFonts=sorted(fonts),
                embeddedImageCount=sum(p.imageCount for p in pages),
                annotationCount=sum(p.annotationCount for p in pages),
                annotationsSummary=annotations,
                hasAcroForm=has_form,
                hasXfa=has_form and "/XFA" in form,
                formFieldCount=len(list(pdf.acroform.fields)) if has_form else 0,
                hasExtractableText=any(p.hasExtractableText for p in pages),
                scannedPagesCount=scanned,
                needsOcr=scanned > 0,
                pages=pages,
                warnings=warnings,
            )


INFORMATION = {
    "title": "/Title", "author": "/Author", "subject": "/Subject", "keywords": "/Keywords",
    "creator": "/Creator", "producer": "/Producer",
    "creationDate": "/CreationDate", "modDate": "/ModDate",
}


def document_information(pdf: Pdf) -> dict[str, str | None]:
    info = pdf.trailer.get("/Info")
    values = {name: info.get(key) if isinstance(info, Dictionary) else None
              for name, key in INFORMATION.items()}
    return {k: decode(v) if isinstance(v, pikepdf.String) else None for k, v in values.items()}


def _walk_resources(resources: Any, fonts: set[str], seen: set[tuple[int, int]]) -> int:
    """Collect font names and return the number of images, also inside of form objects."""
    if not isinstance(resources, Dictionary):
        return 0
    for font in _values(resources.get("/Font")):
        if isinstance(font, Dictionary) and isinstance(font.get("/BaseFont"), Name):
            fonts.add(str(font.BaseFont)[1:])
    images = 0
    for item in _values(resources.get("/XObject")):
        if not isinstance(item, pikepdf.Stream) or item.objgen in seen:
            continue
        seen.add(item.objgen)
        if item.get("/Subtype") == Name.Image:
            images += 1
        else:
            images += _walk_resources(item.get("/Resources"), fonts, seen)
    return images


def _values(value: Any) -> list[Any]:
    return list(value.values()) if isinstance(value, Dictionary) else []
