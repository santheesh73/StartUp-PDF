"""Reads results the way another program does, not by looking for bytes in the file."""

import io

import pikepdf
import pypdfium2 as pdfium


def text_of(content: bytes) -> str:
    pdf = pdfium.PdfDocument(content)
    try:
        return "\n".join(page.get_textpage().get_text_bounded() for page in pdf)
    finally:
        pdf.close()


def page_widths(content: bytes) -> list[float]:
    with pikepdf.open(io.BytesIO(content)) as pdf:
        return [float(page.mediabox[2]) for page in pdf.pages]
