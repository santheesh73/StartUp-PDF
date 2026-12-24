"""Prepares a PDF for layout analysis and reads its characters."""

import io
import math
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import pdfplumber
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from pdfminer.pdfinterp import PDFPageInterpreter
from pdfminer.utils import decode_text
from pdfplumber.page import PDFPageAggregatorWithMarkedContent
from pdfplumber.pdf import PDF

from app.engines.pdf.document import ToolError, document_bytes, open_document

UNKNOWN = "\ufffd"


def prepared(path: Path) -> bytes:
    """The document in a form that every library can read, with sideways pages upright."""
    with open_document(path) as pdf:  # Refuses damaged, protected and very long files
        if "/AcroForm" in pdf.Root:
            # What has been filled in becomes normal text of the page
            pdf.generate_appearance_streams()
            pdf.flatten_annotations("screen")
        angles = _text_angles(document_bytes(pdf))
        for page, angle in zip(pdf.pages, angles, strict=True):
            if angle is not None:
                page.rotate(angle, relative=False)
        return document_bytes(pdf)


def _text_angles(data: bytes) -> list[int | None]:
    """The direction in which most text of each page was written."""
    angles: list[int | None] = []
    document = pdfium.PdfDocument(data)
    try:
        for page in document:
            found: Counter[int] = Counter()
            for item in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_TEXT], max_depth=5):
                matrix = item.get_matrix()
                degrees = math.degrees(math.atan2(matrix.b, matrix.a))
                if abs(degrees / 90 - round(degrees / 90)) < 0.02:
                    found[round(degrees / 90) % 4 * 90] += 1
            angles.append(found.most_common(1)[0][0] if found else None)
            page.close()
    finally:
        document.close()
    return angles


class _Reader(PDFPageAggregatorWithMarkedContent):
    """Also reads /ActualText, which says what a group of glyphs stands for.

    Programs write it for scripts such as Tamil, whose glyphs are not in reading order.
    """

    def __init__(self, *arguments: Any, **options: Any) -> None:
        super().__init__(*arguments, **options)
        self.spans: list[tuple[str | None, list[Any]]] = []

    def begin_tag(self, tag: Any, props: Any = None) -> None:
        super().begin_tag(tag, props)
        actual = props.get("ActualText") if isinstance(props, dict) else None
        self.spans.append((decode_text(actual) if isinstance(actual, bytes) else None, []))

    def begin_page(self, page: Any, ctm: Any) -> None:
        super().begin_page(page, ctm)
        self.spans.clear()

    def render_char(self, *arguments: Any, **options: Any) -> float:
        advance = super().render_char(*arguments, **options)
        char: Any = self.cur_item._objs[-1]
        text = char._text
        if text.startswith("(cid:") or any(unicodedata.category(c) == "Cc" for c in text):
            char._text = UNKNOWN
        for actual, chars in self.spans:
            if actual is not None:
                chars.append(char)
        return float(advance)

    def end_tag(self) -> None:
        super().end_tag()
        actual, chars = self.spans.pop() if self.spans else (None, [])
        if actual is None or not chars or len({round(c.matrix[5]) for c in chars}) > 1:
            return  # Text over several lines would lose its place
        container: Any = self.cur_item
        first, others = chars[0], {id(char) for char in chars[1:]}
        first._text = actual
        first.set_bbox((
            min(c.x0 for c in chars), min(c.y0 for c in chars),
            max(c.x1 for c in chars), max(c.y1 for c in chars),
        ))
        container._objs = [item for item in container._objs if id(item) not in others]


def read_page(document: PDF, page: Any) -> None:
    """Make pdfplumber use the characters that this module reads."""
    device = _Reader(document.rsrcmgr, pageno=page.page_number, laparams=document.laparams)
    PDFPageInterpreter(document.rsrcmgr, device).process_page(page.page_obj)
    page._layout = device.get_result()


def open_for_layout(data: bytes) -> PDF:
    document = pdfplumber.open(io.BytesIO(data))
    known = unknown = 0
    for page in document.pages:
        read_page(document, page)
        text = "".join(char["text"] for char in page.chars)
        unknown += text.count(UNKNOWN)
        known += len(text.strip())
    if unknown > 0.3 * known:
        document.close()
        raise ToolError(
            "The fonts of this document do not say which characters they show, so its text "
            "cannot be read. Use OCR first.",
            "NO_TEXT_FOUND",
        )
    return document
