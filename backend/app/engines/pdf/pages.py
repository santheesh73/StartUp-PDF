"""Page selections and page geometry."""

import re
from collections.abc import Iterable

from pikepdf import Page

from app.engines.pdf.document import InvalidParameters


def parse_pages(value: object, page_count: int) -> list[int]:
    """Turn a page selection into sorted, unique 0-based indices.

    Accepts None, "all", "odd", "even", text such as "1-3, 5; 7", or a list of numbers.
    """
    if value is None:
        return list(range(page_count))
    if isinstance(value, bool):
        raise InvalidParameters("Invalid 'pages' value.")
    if isinstance(value, int):
        value = [value]
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("", "all"):
            return list(range(page_count))
        if text == "odd":
            return list(range(0, page_count, 2))
        if text == "even":
            return list(range(1, page_count, 2))
        value = [part for part in re.split(r"[,;\s]+", re.sub(r"\s*-\s*", "-", text)) if part]
    if not isinstance(value, Iterable):
        raise InvalidParameters("Invalid 'pages' value.")
    selected: set[int] = set()
    for part in value:
        selected.update(_span(part, page_count))
    return sorted(selected)


def _span(part: object, page_count: int) -> range:
    if isinstance(part, (list, tuple)) and len(part) == 2:
        bounds = [str(part[0]), str(part[1])]
    elif isinstance(part, (int, str)) and not isinstance(part, bool):
        bounds = str(part).strip().split("-") if not str(part).strip().startswith("-") else [""]
    else:
        raise InvalidParameters("Invalid page number.")
    if len(bounds) > 2 or not all(b.strip().isascii() and b.strip().isdigit() for b in bounds):
        raise InvalidParameters("Page numbers must look like 1-3, 5.")
    first, last = int(bounds[0]), int(bounds[-1])
    if first < 1 or last > page_count or first > last:
        raise InvalidParameters(f"Page {bounds[-1]} is out of bounds (1 to {page_count}).")
    return range(first - 1, last)


def parse_ranges(value: object, page_count: int) -> list[list[int]]:
    """Turn split ranges into one list of 0-based indices per output file."""
    if value is None or value == "" or value == "all":
        return [[i] for i in range(page_count)]
    if isinstance(value, str) and value.strip().lower() not in ("odd", "even"):
        text = re.sub(r"\s*-\s*", "-", value.strip())
        parts: list[object] = [p for p in re.split(r"[,;\s]+", text) if p]
    elif isinstance(value, (list, tuple)):
        parts = list(value)
    else:
        return [parse_pages(value, page_count)]
    groups = []
    for part in parts:
        if isinstance(part, dict):
            part = [part.get("from", part.get("start")), part.get("to", part.get("end"))]
        groups.append(list(_span(part, page_count)))
    if not groups:
        raise InvalidParameters("Choose at least one page range.")
    return groups


def visible_box(page: Page) -> tuple[float, float, float, float]:
    """The visible area (crop box within the media box) in PDF units, unrotated."""
    media = _ordered([float(v) for v in page.mediabox])
    crop = _ordered([float(v) for v in page.cropbox])
    box = (
        max(media[0], crop[0]), max(media[1], crop[1]),
        min(media[2], crop[2]), min(media[3], crop[3]),
    )
    return box if box[2] > box[0] and box[3] > box[1] else media


def _ordered(box: list[float]) -> tuple[float, float, float, float]:
    return min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])


def rotation(page: Page) -> int:
    return int(page.rotation) % 360


def visual_size(page: Page) -> tuple[float, float]:
    """Width and height as the reader sees the page, after rotation."""
    x0, y0, x1, y1 = visible_box(page)
    if rotation(page) in (90, 270):
        return y1 - y0, x1 - x0
    return x1 - x0, y1 - y0


def visual_matrix(page: Page) -> tuple[float, float, float, float, float, float]:
    """Matrix from visual coordinates (origin bottom left, as displayed) to page space."""
    x0, y0, x1, y1 = visible_box(page)
    return {
        90: (0.0, 1.0, -1.0, 0.0, x1, y0),
        180: (-1.0, 0.0, 0.0, -1.0, x1, y1),
        270: (0.0, -1.0, 1.0, 0.0, x0, y1),
    }.get(rotation(page), (1.0, 0.0, 0.0, 1.0, x0, y0))


def visual_rect(
    page: Page, x: float, y: float, width: float, height: float
) -> tuple[float, float, float, float]:
    """Convert a displayed box (origin top left) to a rectangle in page space."""
    a, b, c, d, e, f = visual_matrix(page)
    _, page_height = visual_size(page)
    corners = [(x, page_height - y), (x + width, page_height - y - height)]
    points = [(a * px + c * py + e, b * px + d * py + f) for px, py in corners]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)
