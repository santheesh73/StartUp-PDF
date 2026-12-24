"""Drawing text with the bundled fonts, including shaped Indian scripts."""

import math
from functools import cache
from pathlib import Path
from typing import Any

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfgen.textobject import bidiShapedText

from app.engines.pdf.document import ToolError

FONTS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
FAMILIES = [
    "NotoSans-Regular", "NotoSansTamil-Regular", "NotoSansDevanagari-Regular",
    "NotoSansTelugu-Regular", "NotoSansKannada-Regular", "NotoSansMalayalam-Regular",
    "NotoSansBengali-Regular", "NotoSansGujarati-Regular", "NotoSansGurmukhi-Regular",
]
BOLD = "NotoSans-Bold"
# These belong to the text around them and have no script of their own
NEUTRAL = set(" \u00a0\u200b\u200c\u200d\u0964\u0965")


@cache
def _glyphs(name: str) -> frozenset[int]:
    font = TTFont(name, str(FONTS / f"{name}.ttf"), shapable=True)
    pdfmetrics.registerFont(font)
    return frozenset(font.face.charToGlyph)


UNKNOWN = "?"  # Stands for characters that cannot be drawn, where that is acceptable


def font_runs(
    text: str, bold: bool = False, replacement: str | None = None
) -> list[tuple[str, str]]:
    """Split text into (font, part) runs.

    Fails if a character cannot be drawn, unless a replacement for it is given.
    """
    names = [BOLD, *FAMILIES] if bold else FAMILIES
    runs: list[tuple[str, str]] = []
    for char in text.replace("\t", "    "):
        current = runs[-1][0] if runs else None
        if current and (char in NEUTRAL or ord(char) in _glyphs(current)) and not (
            current != names[0] and char.isascii() and char not in NEUTRAL
        ):
            runs[-1] = (current, runs[-1][1] + char)
            continue
        name = next((n for n in names if ord(char) in _glyphs(n) or char in NEUTRAL), None)
        if name is None and replacement:
            char, name = replacement, names[0]
        if name is None:
            raise ToolError(
                "The text has characters that cannot be drawn. Latin, Greek, Cyrillic and "
                "Indian scripts are supported.",
                "UNSUPPORTED_CHARACTERS",
            )
        runs.append((name, char))
    return runs


def text_width(
    text: str, size: float, bold: bool = False, replacement: str | None = None
) -> float:
    return sum(_run_width(name, part, size) for name, part in font_runs(text, bold, replacement))


def _run_width(name: str, part: str, size: float) -> float:
    shape: Any = bidiShapedText
    return float(shape(part, None, fontName=name, fontSize=size, shaping=True)[1])


def draw_text(
    canvas: Canvas,
    x: float,
    y: float,
    text: str,
    size: float,
    *,
    bold: bool = False,
    italic: bool = False,
    replacement: str | None = None,
) -> float:
    """Draw one line with its baseline at y. Returns the width."""
    canvas.saveState()
    canvas.translate(x, y)
    if italic:
        canvas.transform(1, 0, math.tan(math.radians(12)), 1, 0, 0)
    offset = 0.0
    for name, part in font_runs(text, bold, replacement):
        canvas.setFont(name, size)
        canvas.drawString(offset, 0, part, shaping=True)
        offset += _run_width(name, part, size)
    canvas.restoreState()
    return offset


def fit_size(text: str, size: float, width: float, bold: bool = False) -> float:
    """The largest size up to `size` at which the text fits the width."""
    needed = text_width(text, size, bold)
    return size if needed <= width or needed == 0 else size * width / needed


def wrap_text(
    text: str, size: float, width: float, bold: bool = False, replacement: str | None = None
) -> list[str]:
    """Break one paragraph into lines that fit the width."""

    def fits(part: str) -> bool:
        return text_width(part, size, bold, replacement) <= width

    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if fits(candidate):
            current = candidate
            continue
        if current:
            lines.append(current)
        while len(word) > 1 and not fits(word):
            cut = len(word) - 1
            while cut > 1 and not fits(word[:cut]):
                cut -= max(1, cut // 10)
            lines.append(word[:cut])
            word = word[cut:]
        current = word
    return [*lines, current] if current else lines
