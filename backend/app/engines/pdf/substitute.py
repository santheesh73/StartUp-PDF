"""Embedding fonts that a document only names.

The Liberation fonts have the same character widths as Helvetica/Arial, Times and Courier,
so pages keep their layout.
"""

import io
from functools import cache
from typing import Any

import pikepdf
from fontTools import agl, subset
from fontTools.ttLib import TTFont
from pikepdf import Array, Dictionary, Name, Pdf

from app.engines.pdf.document import dictionaries
from app.engines.pdf.text import FONTS

FAMILIES = {
    "helvetica": "Sans", "arial": "Sans", "arialmt": "Sans", "liberationsans": "Sans",
    "times": "Serif", "timesnewroman": "Serif", "timesnewromanps": "Serif",
    "timesnewromanpsmt": "Serif", "liberationserif": "Serif",
    "courier": "Mono", "couriernew": "Mono", "couriernewps": "Mono", "couriernewpsmt": "Mono",
    "liberationmono": "Mono",
}
CODECS = {"/WinAnsiEncoding": "cp1252", "/MacRomanEncoding": "mac_roman"}
# Where the built-in encoding of the standard fonts differs from WinAnsi
STANDARD = {
    39: "quoteright", 96: "quoteleft", 164: "fraction", 166: "florin", 168: "currency",
    169: "quotesingle", 170: "quotedblleft", 172: "guilsinglleft", 173: "guilsinglright",
    174: "fi", 175: "fl", 177: "endash", 178: "dagger", 179: "daggerdbl", 180: "periodcentered",
    183: "bullet", 184: "quotesinglbase", 185: "quotedblbase", 186: "quotedblright",
    188: "ellipsis", 189: "perthousand", 193: "grave", 194: "acute", 195: "circumflex",
    196: "tilde", 197: "macron", 198: "breve", 199: "dotaccent", 200: "dieresis", 202: "ring",
    203: "cedilla", 205: "hungarumlaut", 206: "ogonek", 207: "caron", 208: "emdash",
    225: "AE", 227: "ordfeminine", 232: "Lslash", 233: "Oslash", 234: "OE", 235: "ordmasculine",
    241: "ae", 245: "dotlessi", 248: "lslash", 249: "oslash", 250: "oe", 251: "germandbls",
}


def embed_missing_fonts(pdf: Pdf) -> tuple[int, list[str]]:
    """Embed what can be embedded. Returns the number of fonts and the names left over."""
    done, left = 0, []
    used: set[int] | None = None
    for font in dictionaries(pdf):
        if not isinstance(font, Dictionary) or font.get("/Type") != Name.Font:
            continue
        if font.get("/Subtype") not in (Name.Type1, Name.TrueType, Name.MMType1):
            continue
        details = font.get("/FontDescriptor")
        if isinstance(details, Dictionary) and any(
            key in details for key in ("/FontFile", "/FontFile2", "/FontFile3")
        ):
            continue
        name = str(font.get("/BaseFont", "/")).removeprefix("/")
        file = _file(name)
        if file is None:
            left.append(name)
            continue
        if used is None:
            used = _codes_in_use(pdf)
        _embed(pdf, font, file, used)
        done += 1
    return done, sorted(set(left))


def _file(name: str) -> str | None:
    plain = name.split("+")[-1].lower().replace(" ", "")
    base = plain.replace(",", "-").split("-")[0]
    family = FAMILIES.get(base)
    style = plain[len(base):]
    if family is None:
        return None
    bold = "bold" in style
    italic = "italic" in style or "oblique" in style
    ending = {(False, False): "Regular", (True, False): "Bold", (False, True): "Italic",
              (True, True): "BoldItalic"}[(bold, italic)]
    return f"Liberation{family}-{ending}"


def _codes_in_use(pdf: Pdf) -> set[int]:
    """All bytes in text that is drawn anywhere in the document."""
    found: set[int] = set()
    streams: list[Any] = [
        o for o in pdf.objects
        if isinstance(o, pikepdf.Stream) and o.get("/Subtype") == Name.Form
    ]
    for source in [*pdf.pages, *streams]:
        try:
            shown: list[Any] = list(pikepdf.parse_content_stream(source, "Tj TJ ' \""))
            for operands, operator in shown:
                parts = operands[-1] if str(operator) == "TJ" else operands[-1:]
                for part in parts:
                    if isinstance(part, pikepdf.String):
                        found.update(bytes(part))
        except (pikepdf.PdfError, TypeError, IndexError):
            return set(range(256))
    return found


def _names(font: Any, used: set[int]) -> tuple[dict[int, str], Any]:
    """Characters of the codes 32 to 255, and the encoding entry for the new font."""
    given = font.get("/Encoding")
    base, changes = "/StandardEncoding", {}
    if isinstance(given, Name):
        base = str(given)
    elif isinstance(given, Dictionary):
        base = str(given.get("/BaseEncoding", "/StandardEncoding"))
        code = 0
        for item in given.get("/Differences", []):
            if isinstance(item, Name):
                changes[code] = str(item).removeprefix("/")
                code += 1
            else:
                code = int(item)
    if base not in CODECS:
        base, changes = "/WinAnsiEncoding", {**STANDARD, **changes}
    changes = {code: glyph for code, glyph in changes.items() if code in used}
    chars = {}
    for code in range(32, 256):
        text = bytes([code]).decode(CODECS[base], errors="ignore")
        if text:
            chars[code] = text
    for code, glyph in changes.items():
        text = agl.toUnicode(glyph)
        if len(text) == 1:
            chars[code] = text
    if not changes:
        return chars, Name(base)
    listed = Array()
    for code, glyph in sorted(changes.items()):
        listed.append(code)
        listed.append(Name(f"/{glyph}"))
    return chars, Dictionary(Type=Name.Encoding, BaseEncoding=Name(base), Differences=listed)


@cache
def _program(file: str, characters: frozenset[str]) -> tuple[bytes, dict[str, int], dict[str, Any]]:
    options = subset.Options(notdef_outline=True, hinting=False, layout_features=[])
    options.drop_tables += ["GSUB", "GPOS", "GDEF", "FFTM"]
    font = TTFont(FONTS / "liberation" / f"{file}.ttf")
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=[ord(c) for c in characters])
    cutter.subset(font)
    buffer = io.BytesIO()
    font.save(buffer)
    scale = 1000 / font["head"].unitsPerEm
    cmap, metrics = font.getBestCmap(), font["hmtx"]
    widths = {chr(c): round(metrics[g][0] * scale) for c, g in cmap.items()}
    head, extra, post = font["head"], font["OS/2"], font["post"]
    details = {
        "FontBBox": [round(v * scale) for v in (head.xMin, head.yMin, head.xMax, head.yMax)],
        "ItalicAngle": round(post.italicAngle, 2),
        "Ascent": round(font["hhea"].ascent * scale),
        "Descent": round(font["hhea"].descent * scale),
        "CapHeight": round(extra.sCapHeight * scale),
        "Missing": round(metrics[".notdef"][0] * scale),
    }
    return buffer.getvalue(), widths, details


def _embed(pdf: Pdf, font: Any, file: str, used: set[int]) -> None:
    chars, encoding = _names(font, used)
    data, widths, details = _program(file, frozenset(chars.values()))
    name = Name(f"/SPDFAA+{file}")
    flags = 32 | (1 if "Mono" in file else 0) | (2 if "Serif" in file else 0) | (
        64 if "Italic" in file else 0
    )
    stream = pikepdf.Stream(pdf, data)
    stream.Length1 = len(data)
    font.Subtype = Name.TrueType
    font.BaseFont = name
    font.Encoding = encoding
    font.FirstChar, font.LastChar = 32, 255
    font.Widths = Array(
        widths.get(chars.get(code, ""), details["Missing"]) for code in range(32, 256)
    )
    font.FontDescriptor = pdf.make_indirect(Dictionary(
        Type=Name.FontDescriptor, FontName=name, Flags=flags,
        FontBBox=Array(details["FontBBox"]), ItalicAngle=details["ItalicAngle"],
        Ascent=details["Ascent"], Descent=details["Descent"], CapHeight=details["CapHeight"],
        StemV=120 if "Bold" in file else 80, MissingWidth=details["Missing"], FontFile2=stream,
    ))
