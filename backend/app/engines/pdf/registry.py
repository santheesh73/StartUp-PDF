"""Which function runs each tool."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.engines.pdf.document import InvalidParameters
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

_IMAGE_PAGE = "margin pageSize"
_VISUAL = "pageNumber page x y width height signatureType signerName imageBase64"

# The settings of each tool. Any other name is refused, because the user would believe that it works
SETTINGS: dict[str, frozenset[str]] = {tool: frozenset(names.split()) for tool, names in {
    "merge-pdf": "",
    "split-pdf": "ranges pages",
    "extract-pages": "pages",
    "remove-pages": "pages",
    "organize-pages": "order pages",
    "rotate-pdf": "angle pages",
    "crop-pdf": "cropBox margins left right top bottom pages",
    "page-numbers": "position fontSize startNumber format pages",
    "watermark": "text opacity rotation fontSize pages",
    "pdf-to-jpg": "dpi quality pages page",
    "jpg-to-pdf": _IMAGE_PAGE,
    "scan-to-pdf": f"{_IMAGE_PAGE} ocr language",
    "protect-pdf": "password userPassword ownerPassword permissions",
    "unlock-pdf": "password",
    "ocr-pdf": "language pages",
    "compress-pdf": "profile targetDpi imageQuality downsampleImages stripMetadata",
    "sign-pdf": f"mode visual visualSignature certPem keyPem keyPassword reason location "
                f"contactInfo {_VISUAL}",
    "compare-pdf": "",
    "edit-pdf": "operations",
    "pdf-forms": "fieldValues formValues fields flatten",
    "pdf-to-pdfa": "conformanceLevel level",
    "repair-pdf": "",
    "redact-pdf": "dpi regions sanitizeMetadata targetText text terms",
    "word-to-pdf": "",
    "powerpoint-to-pdf": "",
    "excel-to-pdf": "sheets fitColumnsToPage showGridlines",
    "html-to-pdf": "pageSize landscape",
    "pdf-to-word": "",
    "pdf-to-excel": "",
    "pdf-to-powerpoint": "",
    "pdf-to-markdown": "",
    "ai-summarizer": "userConsent maxWords",
    "translate-pdf": "userConsent targetLanguage",
}.items()}


def check_settings(tool_id: str, parameters: dict[str, Any]) -> None:
    if unknown := sorted(set(parameters) - SETTINGS[tool_id]):
        known = ", ".join(sorted(SETTINGS[tool_id])) or "none"
        raise InvalidParameters(
            f"This tool has no setting '{unknown[0][:40]}'. Its settings: {known}."
        )
