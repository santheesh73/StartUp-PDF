"""OCR PDF: adds an invisible text layer to scanned pages."""

import io
import tempfile
from pathlib import Path
from typing import Any

import pikepdf
import pypdfium2 as pdfium

from app.engines.pdf.document import ToolError, open_document, save_document
from app.engines.pdf.images import Renderer
from app.engines.pdf.overlay import place_form
from app.engines.pdf.pages import parse_pages, visual_matrix, visual_size
from app.engines.pdf.recognition import DPI, check_language, text_layer
from app.engines.pdf.tools.images import images_to_pdf

# A scan can carry a stamp such as "Page 1 of 20" and still need text recognition
FEW_CHARACTERS = 50


def ocr(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    with open_document(inputs[0]) as pdf:
        language = check_language(parameters.get("language"))
        total = len(pdf.pages)
        chosen = parse_pages(parameters.get("pages"), total)
        layers: list[pikepdf.Pdf] = []
        words = 0
        done, skipped, blank = [], [], []
        output.parent.mkdir(parents=True, exist_ok=True)
        with (
            Renderer(inputs[0]) as renderer,
            tempfile.TemporaryDirectory(dir=output.parent) as folder,
        ):
            for index in chosen:
                if len("".join(renderer.text(index).split())) >= FEW_CHARACTERS:
                    skipped.append(index + 1)
                    continue
                data = text_layer(renderer.image(index, DPI), language, Path(folder))
                found = _words(data)
                if not found:
                    blank.append(index + 1)
                    continue
                layer = pikepdf.open(io.BytesIO(data))
                layers.append(layer)  # Must stay open until the document is saved
                page = pdf.pages[index]
                drawn = layer.pages[0]
                width, height = visual_size(page)
                box = [float(v) for v in drawn.mediabox]
                a, b, c, d, e, f = visual_matrix(page)
                sx, sy = width / box[2], height / box[3]
                form = pdf.copy_foreign(drawn.as_form_xobject())
                place_form(page, form, (a * sx, b * sx, c * sy, d * sy, e, f))
                words += found
                done.append(index + 1)
        if not done:
            if blank:
                raise ToolError("No text was recognized on the pages.", "NO_TEXT_RECOGNIZED",
                                {"pages": blank})
            raise ToolError("The pages already have text that can be selected.",
                            "TEXT_LAYER_EXISTS")
        save_document(pdf, output)
        for layer in layers:
            layer.close()
    warnings = ["Recognized text can contain mistakes. Check important words and numbers."]
    if skipped:
        warnings.append(f"Pages that already have text: {', '.join(map(str, skipped))}.")
    if blank:
        warnings.append(f"Pages without recognized text: {', '.join(map(str, blank))}.")
    return {
        "pageCount": total, "language": language, "recognizedPages": done,
        "skippedPages": skipped, "pagesWithoutText": blank, "wordCount": words,
        "searchableTextLayer": True, "warnings": warnings,
    }


def _words(data: bytes) -> int:
    pdf = pdfium.PdfDocument(data)
    try:
        return len(pdf[0].get_textpage().get_text_bounded().split())
    finally:
        pdf.close()


def scan_to_pdf(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    if not parameters.get("ocr"):
        return images_to_pdf(inputs, output, parameters)
    check_language(parameters.get("language"))
    plain = output.with_suffix(".scan.pdf")
    try:
        made = images_to_pdf(inputs, plain, parameters)
        return {**made, **ocr([plain], output, {"language": parameters.get("language")})}
    finally:
        plain.unlink(missing_ok=True)
