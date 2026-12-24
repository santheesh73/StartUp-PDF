"""Which function runs each tool."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.engines.pdf.tools import (
    ai,
    compare,
    compress,
    edit,
    from_pdf,
    geometry,
    images,
    merge,
    ocr,
    pdfa,
    protection,
    redact,
    repair,
    select_pages,
    sign,
    stamp,
    to_pdf,
)

ToolFunction = Callable[[list[Path], Path, dict[str, Any]], dict[str, Any]]

TOOLS: dict[str, ToolFunction] = {
    "merge-pdf": merge.merge,
    "split-pdf": select_pages.split,
    "extract-pages": select_pages.extract,
    "remove-pages": select_pages.remove,
    "organize-pages": select_pages.organize,
    "rotate-pdf": geometry.rotate,
    "crop-pdf": geometry.crop,
    "page-numbers": stamp.add_page_numbers,
    "watermark": stamp.add_watermark,
    "pdf-to-jpg": images.pdf_to_jpg,
    "jpg-to-pdf": images.images_to_pdf,
    "scan-to-pdf": ocr.scan_to_pdf,
    "protect-pdf": protection.protect,
    "unlock-pdf": protection.unlock,
    "ocr-pdf": ocr.ocr,
    "compress-pdf": compress.compress,
    "sign-pdf": sign.sign,
    "compare-pdf": compare.compare,
    "edit-pdf": edit.edit,
    "pdf-forms": edit.fill_form,
    "pdf-to-pdfa": pdfa.to_pdfa,
    "repair-pdf": repair.repair,
    "redact-pdf": redact.redact,
    "word-to-pdf": to_pdf.word_to_pdf,
    "powerpoint-to-pdf": to_pdf.powerpoint_to_pdf,
    "excel-to-pdf": to_pdf.excel_to_pdf,
    "html-to-pdf": to_pdf.html_to_pdf,
    "pdf-to-word": from_pdf.pdf_to_word,
    "pdf-to-excel": from_pdf.pdf_to_excel,
    "pdf-to-powerpoint": from_pdf.pdf_to_powerpoint,
    "pdf-to-markdown": from_pdf.pdf_to_markdown,
    "ai-summarizer": ai.summarize,
    "translate-pdf": ai.translate,
}
