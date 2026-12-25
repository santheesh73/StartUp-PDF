"""PDF to Word, Excel, PowerPoint and Markdown."""

import io
import re
from itertools import groupby
from pathlib import Path
from typing import Any

from PIL import Image
from pptx import Presentation
from pptx.util import Pt

from app.engines.office.excel import write_xlsx
from app.engines.office.layout import DocumentLayout, Figure, Paragraph, Run, Table, analyze_pdf
from app.engines.office.word import write_docx
from app.engines.pdf.document import ToolError, open_document
from app.engines.pdf.images import Renderer, jpeg_bytes


def pdf_to_word(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    layout = analyze_pdf(inputs[0])
    write_docx(layout, output)
    return {
        "outputFormat": "docx", "pageCount": len(layout.pages),
        "tableCount": _count(layout, Table), "imageCount": _count(layout, Figure),
        "warnings": [
            "The layout is approximate. Compare the document with the original.", *layout.warnings
        ],
    }


def _count(layout: DocumentLayout, kind: type) -> int:
    return sum(isinstance(block, kind) for page in layout.pages for block in page.blocks)


def pdf_to_excel(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    missing = ToolError(
        "No tables were found in this document. For a scan, use OCR first.", "NO_TABLES_FOUND"
    )
    try:
        layout = analyze_pdf(inputs[0], figures_wanted=False)
    except ToolError as err:
        raise missing if err.code == "NO_TEXT_FOUND" else err from err
    tables = write_xlsx(layout, output)
    if not tables:
        raise missing
    return {
        "outputFormat": "xlsx", "pageCount": len(layout.pages), "tableCount": tables,
        "warnings": ["Only the tables were taken over, not the other text.", *layout.warnings],
    }


# PowerPoint accepts sides of 1 to 56 inches
MIN_SIDE, MAX_SIDE = 72.0, 4032.0


def pdf_to_powerpoint(
    inputs: list[Path], output: Path, parameters: dict[str, Any]
) -> dict[str, Any]:
    with open_document(inputs[0]) as pdf:
        count = len(pdf.pages)
    presentation = Presentation()
    blank = presentation.slide_layouts[6]
    with Renderer(inputs[0]) as renderer:
        for index in range(count):
            width, height = renderer.size(index)
            image = renderer.image(index, min(200.0, 4000 * 72 / max(width, height)))
            if index == 0:
                # All slides of a presentation have one size, which the first page sets
                scale = max(1.0, MIN_SIDE / min(width, height))
                scale = min(scale, MAX_SIDE / max(width, height))
                slide_width, slide_height = width * scale, height * scale
                presentation.slide_width = Pt(slide_width)
                presentation.slide_height = Pt(slide_height)
            slide = presentation.slides.add_slide(blank)
            fit = min(slide_width / width, slide_height / height)
            picture = slide.shapes.add_picture(
                io.BytesIO(_picture(image)), Pt((slide_width - width * fit) / 2),
                Pt((slide_height - height * fit) / 2), Pt(width * fit), Pt(height * fit),
            )
            text = _clean(renderer.text(index))
            picture.name = f"Page {index + 1}"
            picture._element.nvPicPr.cNvPr.set("descr", text[:1000] or f"Page {index + 1}")
            if text:
                slide.notes_slide.notes_text_frame.text = text
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as file:
        presentation.save(file)
    return {
        "outputFormat": "pptx", "pageCount": count,
        "warnings": ["The slides are images. The text of each page is in the notes."],
    }


def _picture(image: Image.Image) -> bytes:
    """PNG for text and drawings, JPEG for photos."""
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    if buffer.tell() <= 400_000:
        return buffer.getvalue()
    return min(buffer.getvalue(), jpeg_bytes(image, 90), key=len)


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", text).strip()


def pdf_to_markdown(
    inputs: list[Path], output: Path, parameters: dict[str, Any]
) -> dict[str, Any]:
    layout = analyze_pdf(inputs[0], figures_wanted=False)
    parts = [_block(block) for page in layout.pages for block in page.blocks]
    parts = [part for part in parts if part]
    text = ""
    for part, following in zip(parts, [*parts[1:], ""], strict=True):
        # The items of one list follow each other without an empty line
        same_list = _list_kind(part) and _list_kind(part) == _list_kind(following)
        text += part + ("\n" if same_list else "\n\n")
    text = text.rstrip() + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    with Renderer(inputs[0]) as renderer:
        has_images = renderer.has_images()
    warnings = list(layout.warnings)
    if has_images:
        warnings.append("Images are not part of the Markdown file.")
    return {
        "outputFormat": "md", "pageCount": len(layout.pages),
        "tableCount": _count(layout, Table), "warnings": warnings,
    }


_NUMBERED = re.compile(r"^\(?(\d{1,3})[.)]\s+")


def _list_kind(part: str) -> str:
    return "bullet" if part.startswith("- ") else "number" if re.match(r"\d+\. ", part) else ""


def _block(block: object) -> str:
    if isinstance(block, Table):
        grid = [[""] * len(block.col_widths) for _ in range(block.row_count)]
        for cell in block.cells:
            grid[cell.row][cell.col] = _escape(cell.text).replace("\n", "<br>").strip()
        rows = ["| " + " | ".join(row) + " |" for row in grid]
        return "\n".join([rows[0], "|" + " --- |" * len(block.col_widths), *rows[1:]])
    if not isinstance(block, Paragraph):
        return ""
    if block.heading:
        return f"{'#' * block.heading} {_escape(block.text).strip()}"
    if block.bullet:
        return f"- {_styled(block.runs)}"
    number = _NUMBERED.match(block.text)
    text = _styled(block.runs)
    if number and text.startswith(number[0]):
        return f"{number[1]}. {text[number.end():]}"
    return re.sub(r"^(#{1,6}\s|>|[-+]\s|\d+[.)]\s)", r"\\\1", text)


def _styled(runs: list[Run]) -> str:
    text = ""
    # Neighbours that only differ in colour, size or font need no new marks
    for mark, group in groupby(runs, lambda r: "**" * r.style.bold + "*" * r.style.italic):
        inner = _escape("".join(run.text for run in group).replace("\t", " "))
        core = inner.strip()
        text += inner.replace(core, f"{mark}{core}{mark}", 1) if core and mark else inner
    return text.strip()


def _escape(text: str) -> str:
    return re.sub(r"([\\`*_\[\]<|])", r"\\\1", text)
