"""Drawing text with the bundled fonts, including shaped Indian scripts.

HarfBuzz decides which glyphs are drawn and where. ReportLab can only draw characters, and
its own shaping puts vowel signs such as the one in கை on the wrong side. So every glyph
gets a private character here, and the PDF says which text that stands for.
"""

import math
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import cache, lru_cache
from pathlib import Path
from typing import Any, cast

import uharfbuzz as hb
from reportlab.pdfbase import pdfmetrics, ttfonts
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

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


_codes: dict[tuple[str, int, str], int] = {}  # Font, glyph and text to private character
_meanings: dict[int, str] = {}
_FIRST_CODE = 0xF0000
_reportlab_cmap = ttfonts.makeToUnicodeCMap


def _to_unicode_cmap(name: str, subset: list[int]) -> str:
    """Name the text of the private characters, so that it can be copied and searched."""
    lines = _reportlab_cmap(name, [0 if code in _meanings else code for code in subset]).split("\n")
    start = next(i for i, line in enumerate(lines) if line.endswith("beginbfchar")) + 1
    for place, code in enumerate(subset):
        if code in _meanings:
            text = _meanings[code].encode("utf-16-be").hex().upper()
            lines[start + place] = f"<{place:02X}> <{text}>"
    return "\n".join(lines)


cast(Any, ttfonts).makeToUnicodeCMap = _to_unicode_cmap


def _glyph_char(font: TTFont, glyph: int, text: str, advance: float) -> str:
    if len(text) == 1 and font.face.charToGlyph.get(ord(text)) == glyph:
        return text
    key = (font.fontName, glyph, text)
    if key not in _codes:
        code = _codes[key] = _FIRST_CODE + len(_codes)
        _meanings[code] = text
        font.face.charToGlyph[code] = glyph
        font.face.charWidths[code] = advance
    return chr(_codes[key])


@dataclass
class _Part:
    """Glyphs with their places, for a font size of 1."""

    syllable: str  # What several glyphs mean together. Empty for ordinary characters
    pieces: list[tuple[float, float, str]] = field(default_factory=list)


@lru_cache(4096)
def _shape(name: str, text: str) -> tuple[list[_Part], float]:
    """The parts of a text, and its width for a font size of 1."""
    _glyphs(name)
    font = cast(TTFont, pdfmetrics.getFont(name))
    shaper = hb.Font(cast(Any, font).hbFace)
    shaper.scale = (1000, 1000)
    buffer = hb.Buffer()
    buffer.add_codepoints([ord(char) for char in text])
    buffer.guess_segment_properties()
    hb.shape(shaper, buffer)
    infos = buffer.glyph_infos
    sizes = Counter(info.cluster for info in infos)
    starts = [*sorted(sizes), len(text)]
    texts = {a: text[a:b] for a, b in zip(starts, starts[1:], strict=False)}

    parts: list[_Part] = []
    pen = expected = 0.0
    previous = -1
    for info, position in zip(infos, buffer.glyph_positions, strict=True):
        syllable = texts[info.cluster] if sizes[info.cluster] > 1 else ""
        is_first = info.cluster != previous
        previous = info.cluster
        if not parts or (is_first and (syllable or parts[-1].syllable)):
            parts.append(_Part(syllable))
        advance = float(shaper.get_glyph_h_advance(info.codepoint))
        meaning = texts[info.cluster] if is_first else ""
        char = _glyph_char(font, info.codepoint, meaning, advance)
        x, y = (pen + position.x_offset) / 1000, position.y_offset / 1000
        pieces = parts[-1].pieces
        if pieces and y == pieces[-1][1] and abs(x - expected) < 0.0005:
            pieces[-1] = (*pieces[-1][:2], pieces[-1][2] + char)
        else:
            pieces.append((x, y, char))
        expected = x + advance / 1000
        pen += position.x_advance
    return parts, pen / 1000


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
    return _shape(name, part)[1] * size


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
    code: list[str] = cast(Any, canvas)._code
    for name, part in font_runs(text, bold, replacement):
        for shaped in _shape(name, part)[0]:
            if shaped.syllable:  # Programs that read the text take it from here
                text_bytes = b"\xfe\xff" + shaped.syllable.encode("utf-16-be")
                code.append(f"/Span <</ActualText <{text_bytes.hex()}>>> BDC")
            for dx, dy, chars in shaped.pieces:
                line = canvas.beginText(offset + dx * size, dy * size)
                line.setFont(name, size)
                line.textOut(chars)
                canvas.drawText(line)
            if shaped.syllable:
                code.append("EMC")
        offset += _run_width(name, part, size)
    canvas.restoreState()
    return offset


def is_visible(text: str) -> bool:
    """True if at least one character leaves a mark on the page."""
    return any(unicodedata.category(char)[0] in "LNPS" for char in text)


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
