"""Replacing words inside the existing text of a page.

This works only where the page stores readable characters and the font can show the new
text. Everything else is reported as not possible instead of being changed badly.
"""

from typing import Any

import pikepdf
from pikepdf import Page, Pdf

from app.engines.pdf.document import ToolError
from app.engines.pdf.find import normalize

PLAIN = {"/WinAnsiEncoding", "/MacRomanEncoding", "/StandardEncoding"}
TEXT = {"Tj", "TJ", "'", '"'}


def replace_text(pdf: Pdf, page: Page, search: str, replacement: str) -> int:
    """Replace every occurrence and return how many there were."""
    fonts: Any = page.resources.get("/Font") if page.resources else None
    try:
        old, new = search.encode("cp1252"), replacement.encode("cp1252")
        instructions: list[Any] = list(pikepdf.parse_content_stream(page))
    except (UnicodeEncodeError, pikepdf.PdfError) as err:
        raise _impossible() from err

    font = None
    used: dict[str, set[int]] = {}
    found: list[tuple[int, str, bytes]] = []
    for index, (operands, operator) in enumerate(instructions):
        name = str(operator)
        if name == "Tf":
            font = str(operands[0])
        if name not in TEXT or font is None or not operands:
            continue
        shown = _shown(operands[-1])
        used.setdefault(font, set()).update(shown)
        if old in shown:
            found.append((index, font, shown))
    count = 0
    for index, font, shown in found:
        if not _can_show(fonts.get(font) if fonts is not None else None, new, used[font]):
            raise _impossible()
        text = pikepdf.String(shown.replace(old, new))
        operands, operator = instructions[index]
        kept = list(operands[:-1])
        show = pikepdf.Operator("Tj") if str(operator) == "TJ" else operator
        instructions[index] = pikepdf.ContentStreamInstruction([*kept, text], show)
        count += shown.count(old)
    if not count:
        raise _impossible()
    page.obj.Contents = pdf.make_stream(pikepdf.unparse_content_stream(instructions))
    return count


def _shown(operand: object) -> bytes:
    if isinstance(operand, pikepdf.Array):
        return b"".join(bytes(part) for part in operand if isinstance(part, pikepdf.String))
    return bytes(operand) if isinstance(operand, pikepdf.String) else b""


def _can_show(font: object, text: bytes, used: set[int]) -> bool:
    if not isinstance(font, pikepdf.Dictionary) or font.get("/Subtype") == "/Type0":
        return False
    encoding = font.get("/Encoding")
    if isinstance(encoding, pikepdf.Dictionary) and "/Differences" in encoding:
        return set(text) <= used
    descriptor = font.get("/FontDescriptor")
    embedded = isinstance(descriptor, pikepdf.Dictionary) and any(
        key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3")
    )
    if embedded:  # Embedded fonts often hold only the characters that the document uses
        return set(text) <= used
    return encoding is None or str(encoding) in PLAIN


def _impossible() -> ToolError:
    return ToolError(
        "This text cannot be replaced in the page, because of the way it is stored. "
        "Cover it with a rectangle and add new text instead.",
        "TEXT_NOT_REPLACEABLE",
    )


def occurrences(text: str, search: str) -> int:
    return normalize(text).count(normalize(search))
