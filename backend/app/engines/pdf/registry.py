"""Which function runs each tool."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.engines.pdf.tools import (
    geometry,
    images,
    merge,
    protection,
    redact,
    repair,
    select_pages,
    stamp,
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
    "scan-to-pdf": images.images_to_pdf,
    "protect-pdf": protection.protect,
    "unlock-pdf": protection.unlock,
    "repair-pdf": repair.repair,
    "redact-pdf": redact.redact,
}
