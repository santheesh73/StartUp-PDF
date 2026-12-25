"""Finding text on pages and in the hidden parts of a PDF."""

import unicodedata
from collections.abc import Iterator
from typing import Any
from urllib.parse import unquote

import pikepdf
import pypdfium2 as pdfium
from pikepdf import Array, Dictionary, Name, Pdf

Box = tuple[float, float, float, float]
INVISIBLE = {"\u00ad", "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"}
HYPHENS = {"\x02", "\ufffe"}  # PDFium marks a word that is split at the end of a line
COMPACT = 6  # From this length on, spaces are ignored: "S E C R E T" is also a match


def normalize(text: str) -> str:
    """Make text comparable: one form for letters, case, spaces and line breaks."""
    return "".join(char for char, _ in _normalized(text)).strip()


def _normalized(text: str) -> list[tuple[str, int]]:
    """Normalized characters, each with the index of the character it came from."""
    result: list[tuple[str, int]] = []
    skip_break = False
    for index, char in enumerate(text):
        if char in INVISIBLE:
            continue
        if char in HYPHENS:
            skip_break = True
            continue
        if char.isspace() or char == "\x00":
            if not skip_break and result and result[-1][0] != " ":
                result.append((" ", index))
            continue
        skip_break = False
        result += [(c, index) for c in unicodedata.normalize("NFKC", char).casefold()]
    return result


class Terms:
    """The search terms of one job."""

    def __init__(self, terms: list[str]) -> None:
        self.terms = [t for t in dict.fromkeys(normalize(t) for t in terms) if t]
        self.compact = [c for t in self.terms if len(c := t.replace(" ", "")) >= COMPACT]

    def __bool__(self) -> bool:
        return bool(self.terms)

    def spans(self, text: str) -> list[tuple[int, int]]:
        """Start and end (exclusive) of every match, as positions in the given text."""
        chars = _normalized(text)
        found = _search(chars, self.terms)
        found += _search([c for c in chars if c[0] != " "], self.compact)
        return sorted(set(found))

    def match(self, text: str) -> bool:
        if "%" in text and (decoded := unquote(text)) != text and self.match(decoded):
            return True  # Such as a search address in a link
        plain = normalize(text)
        if any(term in plain for term in self.terms):
            return True
        squeezed = plain.replace(" ", "")
        return any(term in squeezed for term in self.compact)

    def remove(self, text: str) -> str:
        for start, end in reversed(self.spans(text)):
            text = text[:start] + text[end:]
        return "" if self.match(text) else text


def _search(chars: list[tuple[str, int]], terms: list[str]) -> list[tuple[int, int]]:
    text = "".join(c for c, _ in chars)
    found = []
    for term in terms:
        at = text.find(term)
        while at >= 0:
            found.append((chars[at][1], chars[at + len(term) - 1][1] + 1))
            at = text.find(term, at + 1)
    return found


def find_on_page(page: Any, terms: Terms, raw_terms: list[str]) -> tuple[list[list[Box]], str]:
    """Boxes of every match in page coordinates, and the text of the page.

    Uses the search of PDFium, and in addition a search that also finds words that are
    split over two lines, spaced out, or written with other forms of the same letters.
    """
    text_page = page.get_textpage()
    try:
        count = text_page.count_chars()
        chars = [_char(text_page, i) for i in range(count)]
        text = "".join(chars)
        spans = set(terms.spans(text))
        for term in raw_terms:
            searcher = text_page.search(term)
            while hit := searcher.get_next():
                spans.add((hit[0], hit[0] + hit[1]))
            searcher.close()
        matches = []
        for start, end in sorted(spans):
            boxes = []
            for index in range(start, end):
                box = _box(text_page, index)
                if box and not chars[index].isspace():
                    boxes.append(box)
            if boxes:
                matches.append(_join(boxes))
        return matches, text
    finally:
        text_page.close()


def _char(text_page: Any, index: int) -> str:
    code = pdfium.raw.FPDFText_GetUnicode(text_page, index)
    return chr(code) if 0 < code < 0x110000 and not 0xD800 <= code < 0xE000 else "\x00"


def _box(text_page: Any, index: int) -> Box | None:
    tight = text_page.get_charbox(index)
    loose = text_page.get_charbox(index, loose=True)
    box = (
        min(tight[0], loose[0]), min(tight[1], loose[1]),
        max(tight[2], loose[2]), max(tight[3], loose[3]),
    )
    return box if box[2] > box[0] and box[3] > box[1] else None


def _join(boxes: list[Box]) -> list[Box]:
    """Join the boxes of letters on one line, so that no gaps between them remain."""
    joined: list[Box] = []
    for box in boxes:
        if joined:
            last = joined[-1]
            height, width = box[3] - box[1], box[2] - box[0]
            same_line = min(last[3], box[3]) - max(last[1], box[1]) > 0.5 * height
            same_column = min(last[2], box[2]) - max(last[0], box[0]) > 0.5 * width
            near = max(box[0] - last[2], last[0] - box[2], box[1] - last[3], last[1] - box[3])
            if (same_line or same_column) and near < 1.5 * max(height, width):
                joined[-1] = (
                    min(last[0], box[0]), min(last[1], box[1]),
                    max(last[2], box[2]), max(last[3], box[3]),
                )
                continue
        joined.append(box)
    return joined


# ---- Text outside of the visible pages ----

BINARY_KEYS = {"/ID", "/Panose", "/CharSet", "/Cert", "/CheckSum", "/O", "/U", "/OE", "/UE"}


def decode(value: pikepdf.String) -> str:
    raw = bytes(value)
    try:
        if raw.startswith((b"\xfe\xff", b"\xff\xfe")):
            return raw.decode("utf-16", "replace")
        if raw.startswith(b"\xef\xbb\xbf"):
            return raw[3:].decode("utf-8", "replace")
        return str(value)
    except UnicodeError:
        return raw.decode("latin-1")


def strings(obj: Any, depth: int = 0) -> Iterator[tuple[Any, Any, str]]:
    """Yield (container, key or index, text) for the text in one object.

    Objects it refers to are not followed. Fonts and colour tables hold binary data only.
    """
    if depth > 40:
        return
    if isinstance(obj, (Dictionary, pikepdf.Stream)):
        if obj.get("/Type") in (Name.Font, Name.FontDescriptor):
            return
        for name, value in list(obj.items()):
            if name in BINARY_KEYS:
                continue
            if isinstance(value, pikepdf.String):
                yield obj, name, decode(value)
            elif _direct(value):
                yield from strings(value, depth + 1)
    elif isinstance(obj, Array):
        if len(obj) and obj[0] in (Name.Indexed, Name.I):
            return
        for index, value in enumerate(list(obj)):
            if isinstance(value, pikepdf.String):
                yield obj, index, decode(value)
            elif _direct(value):
                yield from strings(value, depth + 1)


def _direct(value: Any) -> bool:
    return isinstance(value, (Dictionary, Array)) and not value.is_indirect


def stream_text(stream: pikepdf.Stream) -> tuple[str, list[str]]:
    """Text in a stream: all of it for text data, and the strings of page content."""
    kind, subtype = stream.get("/Type"), stream.get("/Subtype")
    if subtype == Name.Image or kind in (Name.XRef, Name.ObjStm):
        return "", []
    try:
        data = stream.read_bytes()
    except pikepdf.PdfError:
        data = stream.read_raw_bytes()
    if b"begincmap" in data[:2000] or "/Length1" in stream or "/N" in stream:
        return "", []  # Character maps, fonts and colour profiles
    if subtype in (Name.Type1C, Name.CIDFontType0C, Name.OpenType):
        return "", []
    parts: list[str] = []
    try:
        for instruction in pikepdf.parse_content_stream(stream):
            for operand in instruction.operands:
                if isinstance(operand, pikepdf.String):
                    parts.append(decode(operand))
                elif isinstance(operand, Array):
                    parts.append("".join(
                        decode(v) for v in operand if isinstance(v, pikepdf.String)
                    ))
                elif isinstance(operand, Dictionary):
                    parts += [text for _, _, text in strings(operand)]
    except (pikepdf.PdfError, ValueError, TypeError):
        pass
    if data.startswith((b"\xfe\xff", b"\xff\xfe")):
        text = data.decode("utf-16", "replace")
    else:
        text = data.decode("utf-8", "replace")
    return text, parts


def _names(obj: Any, depth: int = 0) -> Iterator[str]:
    """Names that somebody chose, such as the name of a layer. Those of PDF itself are letters."""
    if depth > 40:
        return
    if isinstance(obj, (Dictionary, pikepdf.Stream)):
        if obj.get("/Type") in (Name.Font, Name.FontDescriptor):
            return
        found = [*map(str, obj.keys())]
        inside = list(obj.values())
    elif isinstance(obj, Array):
        found, inside = [], list(obj)
    else:
        return
    for value in inside:
        if isinstance(value, Name):
            found.append(str(value))
        elif _direct(value):
            yield from _names(value, depth + 1)
    yield from (name[1:] for name in found if not name[1:].isascii() or not name[1:].isalpha())


def _in_image_file(obj: Any, terms: Terms) -> bool:
    """True if the data of a picture has a term in it, for example in the notes of a camera."""
    if not isinstance(obj, pikepdf.Stream) or obj.get("/Subtype") != Name.Image:
        return False
    data = obj.read_raw_bytes().lower()
    return any(
        term.encode(code, "ignore") in data
        for term in terms.terms if len(term) >= COMPACT
        for code in ("utf-8", "utf-16-le", "utf-16-be")
    )


def without_notes(jpeg: bytes) -> bytes:
    """Remove comments, camera data and previews from a JPEG file. The picture stays the same."""
    result, at = [jpeg[:2]], 2
    while jpeg[at:at + 1] == b"\xff" and at + 4 <= len(jpeg):
        marker, end = jpeg[at + 1], at + 2 + int.from_bytes(jpeg[at + 2:at + 4])
        if marker == 0xDA:  # The picture itself begins
            break
        # Keep the format (E0), the colour profile (E2) and the colour system (EE)
        if marker != 0xFE and (not 0xE0 <= marker <= 0xEF or marker in (0xE0, 0xE2, 0xEE)):
            result.append(jpeg[at:end])
        at = end
    return b"".join(result) + jpeg[at:]


def hidden_matches(pdf: Pdf, terms: Terms) -> int:
    """Count objects that still hold a search term."""
    count = 0
    # Short terms such as "12" occur in the names and drawing commands of every page
    long = [t for t in terms.terms if len(t) >= COMPACT]
    long_terms = Terms(long)
    for obj in pdf.objects:
        found = (
            any(terms.match(text) for _, _, text in strings(obj))
            or any(long_terms.match(name) for name in _names(obj))
            or _in_image_file(obj, terms)
        )
        if not found and isinstance(obj, pikepdf.Stream):
            text, parts = stream_text(obj)
            plain = normalize(text) if long else ""
            found = any(t in plain for t in long) or any(terms.match(p) for p in parts)
            found = found or terms.match("".join(parts))
        count += found
    return count
