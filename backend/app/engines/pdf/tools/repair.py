"""Repair PDF."""

from pathlib import Path
from typing import Any

import pikepdf
import pypdfium2 as pdfium

from app.engines.pdf.document import (
    InvalidPdf,
    ToolError,
    document_bytes,
    names_page_contents,
    open_document,
)
from app.engines.pdf.images import Renderer


def _open(source: Path, output: Path) -> pikepdf.Pdf:
    try:
        return open_document(source, allow_damaged=True)
    except InvalidPdf:
        pass
    # PDFium rebuilds some files that qpdf gives up on
    try:
        document = pdfium.PdfDocument(source)
        try:
            copy = output.with_suffix(".tmp")
            copy.parent.mkdir(parents=True, exist_ok=True)
            document.save(str(copy))
            data = copy.read_bytes()
        finally:
            document.close()
            copy.unlink(missing_ok=True)
        return open_document(data, allow_damaged=True)
    except (pdfium.PdfiumError, InvalidPdf, OSError) as err:
        raise ToolError(
            "The file is damaged too badly. No pages could be recovered.", "REPAIR_FAILED"
        ) from err


def _content(page: pikepdf.Page) -> bytes:
    contents = page.obj.get("/Contents")
    parts: Any = contents if isinstance(contents, pikepdf.Array) else [contents]
    return b"".join(p.read_bytes() for p in parts if isinstance(p, pikepdf.Stream)).strip()


def repair(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    with _open(inputs[0], output) as pdf:
        problems = len(pdf.check_pdf_syntax()) + len(pdf.get_warnings())
        for index in reversed(range(len(pdf.pages))):
            page = pdf.pages[index]
            try:
                page.mediabox  # noqa: B018 - a page without a size cannot be displayed
            except (AttributeError, ValueError, pikepdf.PdfError):
                page.obj.MediaBox = pikepdf.Array([0, 0, 612, 792])
        data = document_bytes(pdf)
    empty = []
    with open_document(data, allow_damaged=True) as fixed:
        if fixed.check_pdf_syntax():
            raise ToolError("The file could not be repaired completely.", "REPAIR_FAILED")
        count = len(fixed.pages)
        for index, page in enumerate(fixed.pages):
            if not _content(page) and not page.obj.get("/Annots"):
                empty.append(index + 1)
    # Without this entry the pages were already empty before the damage
    had_content = names_page_contents(inputs[0])
    if len(empty) == count and problems and had_content:
        raise ToolError(
            "The file is damaged too badly. The pages have no content.", "REPAIR_FAILED"
        )
    with Renderer(data) as renderer:
        for index in range(count):
            renderer.image(index, 20)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    warnings = []
    if not problems:
        warnings.append("No damage was found. The file was only rewritten.")
    else:
        warnings.append("Compare the result with what you remember. Lost data cannot be restored.")
        if empty:
            pages = ", ".join(map(str, empty))
            warnings.append(f"These pages have no content: {pages}.")
    return {
        "pageCount": count, "damageFound": bool(problems), "problemsFound": problems,
        "emptyPages": empty, "warnings": warnings,
    }
