"""Layout analysis of PDF pages for the PDF-to-Office converters.

Turns positioned characters and drawings into blocks in reading order: paragraphs with
styled runs, tables with merged cells, and figures rendered as images. Built on pdfplumber
(MIT) for text and rulings, and PDFium (BSD/Apache-2.0) for rendering.
"""

import io
import re
import statistics
import threading
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pdfplumber
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image, ImageChops

from app.core.config import settings
from app.engines.conversion.base import ConversionError, InputValidationError

# PDFium is not thread-safe, and conversions run in worker threads.
PDFIUM_LOCK = threading.Lock()

MIN_GUTTER = 10.0
RENDER_DPI = 200
MAX_RENDER_PIXELS = 4000
SCANNED_WARNING = (
    "ocr_required: Page(s) {pages} contain only scanned images without a text layer. "
    "Run OCR first to get editable text."
)

_BULLETS = "•‣◦▪▫●○■□➢➤✓✔\uf0b7\uf0a7\uf0d8\uf0fc"
_BULLET_RE = re.compile(rf"^\s*(?:[{_BULLETS}]|[-–*o](?=\s))\s*")
_MARKER_RE = re.compile(rf"^(?:[{_BULLETS}]|[-–*o]|\(?(?:\d{{1,3}}|[A-Za-z]|[ivxIVX]{{1,5}})[.)])$")
_INVALID_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
_CJK_RE = re.compile("[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef]")

_FONT_ALIASES = {
    "helvetica": "Arial",
    "arial": "Arial",
    "times": "Times New Roman",
    "timesnewroman": "Times New Roman",
    "courier": "Courier New",
    "couriernew": "Courier New",
}


@dataclass(frozen=True)
class Style:
    font: str
    size: float
    bold: bool
    italic: bool
    color: str  # RRGGBB


@dataclass
class Run:
    text: str
    style: Style


@dataclass
class Box:
    x0: float
    top: float
    x1: float
    bottom: float

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    def contains(self, x: float, y: float) -> bool:
        return self.x0 <= x <= self.x1 and self.top <= y <= self.bottom


@dataclass
class Word(Box):
    text: str
    style: Style


@dataclass
class Line(Box):
    """Words on one baseline that belong together horizontally."""

    words: list[Word]

    @property
    def size(self) -> float:
        return max(word.style.size for word in self.words)

    @property
    def text(self) -> str:
        return "".join(run.text for run in self.runs())

    def runs(self) -> list[Run]:
        runs: list[Run] = []
        previous: Word | None = None
        for word in self.words:
            glue = ""
            if previous is not None:
                gap = word.x0 - previous.x1
                if gap > 1.5 * word.style.size:
                    glue = "\t"
                elif gap > 0.12 * word.style.size:
                    glue = " "
            if runs and runs[-1].style == word.style:
                runs[-1].text += glue + word.text
            else:
                if runs:
                    runs[-1].text += glue
                runs.append(Run(word.text, word.style))
            previous = word
        return runs


@dataclass
class Paragraph(Box):
    runs: list[Run]
    line_count: int
    line_pitch: float
    align: str = "left"
    bullet: bool = False
    heading: int = 0

    @property
    def text(self) -> str:
        return "".join(run.text for run in self.runs)

    @property
    def size(self) -> float:
        return max((run.style.size for run in self.runs), default=10.0)


@dataclass
class Cell(Box):
    row: int
    col: int
    row_span: int
    col_span: int
    lines: list[Line] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(line.text.replace("\t", " ") for line in self.lines)


@dataclass
class Table(Box):
    cells: list[Cell]
    row_count: int
    col_widths: list[float]
    ruled: bool

    def right_aligned_columns(self) -> set[int]:
        """Columns whose texts share a right edge but not a left edge, such as numbers."""
        result = set()
        for col in range(len(self.col_widths)):
            lines = [
                line
                for cell in self.cells
                if cell.col == col and cell.col_span == 1
                for line in cell.lines
            ]
            left = [line.x0 for line in lines]
            right = [line.x1 for line in lines]
            if len(lines) >= 2 and max(right) - min(right) < 4 < max(left) - min(left):
                result.add(col)
        return result


@dataclass
class Figure(Box):
    image: bytes


Block = Paragraph | Table | Figure


@dataclass
class PageLayout:
    number: int
    width: float
    height: float
    blocks: list[Block]
    background: bytes | None = None
    invisible_text: bool = False


@dataclass
class DocumentLayout:
    pages: list[PageLayout]
    warnings: list[str]


# --------------------------------------------------------------------------------------
# Characters to words and lines
# --------------------------------------------------------------------------------------


def _hex_color(color: Any) -> str:
    """Convert a PDF gray, RGB or CMYK color to RRGGBB; patterns become black."""
    if isinstance(color, int | float):
        color = (color,)
    if not isinstance(color, tuple | list) or not all(isinstance(c, int | float) for c in color):
        return "000000"
    if len(color) == 1:
        rgb = [color[0]] * 3
    elif len(color) == 3:
        rgb = list(color)
    elif len(color) == 4:
        rgb = [(1 - c) * (1 - color[3]) for c in color[:3]]
    else:
        return "000000"
    return "".join(f"{round(255 * min(1.0, max(0.0, c))):02X}" for c in rgb)


def _font_family(raw_name: str) -> str:
    name = raw_name.split("+", 1)[-1]
    name = re.split(r"[-,]", name)[0]
    name = re.sub(r"(?:PSMT|PS|MT)$", "", name)
    name = re.sub(r"(?:Bold|Italic|Oblique|Regular)+$", "", name) or name
    alias = _FONT_ALIASES.get(name.lower().replace(" ", ""))
    return alias or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name) or "Arial"


def _extract_words(page: Any, offset_x: float, offset_y: float) -> tuple[list[Word], int]:
    """Return the horizontal words and the number of words running in other directions."""
    words: list[Word] = []
    sideways = 0
    for raw in page.dedupe_chars().extract_words(
        x_tolerance_ratio=0.15,
        extra_attrs=["fontname", "size", "non_stroking_color"],
    ):
        text = _INVALID_XML.sub("", raw["text"]).replace("\u00ad", "")
        if not text.strip():
            continue
        if not raw["upright"]:
            sideways += 1
            continue
        name = str(raw["fontname"])
        style = Style(
            font=_font_family(name),
            size=round(float(raw["size"]) * 2) / 2 or 1.0,
            bold=re.search(r"bold|black|heavy|semibold", name, re.I) is not None,
            italic=re.search(r"italic|oblique", name, re.I) is not None,
            color=_hex_color(raw["non_stroking_color"]),
        )
        words.append(
            Word(
                raw["x0"] - offset_x,
                raw["top"] - offset_y,
                raw["x1"] - offset_x,
                raw["bottom"] - offset_y,
                text,
                style,
            )
        )
    return words, sideways


def _drawn_bullets(page: Any, words: list[Word], offset_x: float, offset_y: float) -> list[Word]:
    """Turn small drawn dots in front of a text line, as browsers print them, into bullets."""
    bullets: list[Word] = []
    for shape in [*page.curves, *page.rects]:
        width, height = shape["x1"] - shape["x0"], shape["bottom"] - shape["top"]
        if not (1.5 <= width <= 7 and 0.7 <= width / max(height, 0.1) <= 1.4):
            continue
        x1, y = shape["x1"] - offset_x, (shape["top"] + shape["bottom"]) / 2 - offset_y
        in_row = [w for w in words if w.top < y < w.bottom]
        following = [w for w in in_row if 2 <= w.x0 - x1 <= 20]
        if following and not any(x1 - 25 < w.x1 <= x1 + 1 for w in in_row):
            word = min(following, key=lambda w: w.x0)
            bullets.append(Word(x1 - width, word.top, x1, word.bottom, "\u2022", word.style))
    return bullets


def _bounds(boxes: list[Any]) -> tuple[float, float, float, float]:
    return (
        min(b.x0 for b in boxes),
        min(b.top for b in boxes),
        max(b.x1 for b in boxes),
        max(b.bottom for b in boxes),
    )


def _make_line(words: list[Word]) -> Line:
    return Line(*_bounds(words), words=words)


def _group_rows(words: list[Word]) -> list[list[Word]]:
    """Cluster words that share a baseline, top to bottom."""
    rows: list[list[Word]] = []
    middle = 0.0
    for word in sorted(words, key=lambda w: (w.top + w.bottom) / 2):
        center = (word.top + word.bottom) / 2
        if rows:
            shortest = min(word.height, min(w.height for w in rows[-1]))
            if center - middle <= 0.5 * shortest:
                rows[-1].append(word)
                middle = sum((w.top + w.bottom) / 2 for w in rows[-1]) / len(rows[-1])
                continue
        rows.append([word])
        middle = center
    for row in rows:
        row.sort(key=lambda w: w.x0)
    return rows


def _split_row(row: list[Word]) -> list[Line]:
    """Split a row at wide gaps, keeping list markers attached to their text."""
    segments: list[list[Word]] = [[row[0]]]
    for word in row[1:]:
        previous = segments[-1][-1]
        wide = word.x0 - previous.x1 > 1.2 * max(word.style.size, previous.style.size)
        is_marker = len(segments[-1]) == 1 and _MARKER_RE.match(previous.text) is not None
        if wide and not is_marker:
            segments.append([word])
        else:
            segments[-1].append(word)
    return [_make_line(segment) for segment in segments]


# --------------------------------------------------------------------------------------
# Tables
# --------------------------------------------------------------------------------------


def _edge_index(edges: list[float], value: float) -> int:
    return min(range(len(edges)), key=lambda i: abs(edges[i] - value))


def _merge_close(values: list[float], tolerance: float = 3.0) -> list[float]:
    merged: list[float] = []
    for value in sorted(values):
        if not merged or value - merged[-1] > tolerance:
            merged.append(value)
    return merged


def _ruled_tables(
    page: Any, words: list[Word], offset_x: float, offset_y: float
) -> tuple[list[Table], list[Word]]:
    """Find tables drawn with lines. Returns them with the words left outside."""
    tables: list[Table] = []
    for found in page.find_tables():
        boxes = [
            Box(c[0] - offset_x, c[1] - offset_y, c[2] - offset_x, c[3] - offset_y)
            for c in found.cells
        ]
        columns = _merge_close([b.x0 for b in boxes] + [b.x1 for b in boxes])
        rows = _merge_close([b.top for b in boxes] + [b.bottom for b in boxes])
        cells: list[Cell] = []
        for box in boxes:
            col, col_end = _edge_index(columns, box.x0), _edge_index(columns, box.x1)
            row, row_end = _edge_index(rows, box.top), _edge_index(rows, box.bottom)
            if col_end > col and row_end > row:
                cells.append(
                    Cell(
                        box.x0,
                        box.top,
                        box.x1,
                        box.bottom,
                        row,
                        col,
                        row_end - row,
                        col_end - col,
                    )
                )
        inside: dict[int, list[Word]] = {}
        for index, word in enumerate(words):
            x, y = (word.x0 + word.x1) / 2, (word.top + word.bottom) / 2
            for cell_index, cell in enumerate(cells):
                if cell.contains(x, y):
                    inside.setdefault(cell_index, []).append(words[index])
                    break
        # A grid without text is a drawing (e.g. a chart), not a table.
        if len(inside) < 2 or len(inside) < 0.25 * len(cells):
            continue
        for cell_index, cell_words in inside.items():
            cells[cell_index].lines = [_make_line(row) for row in _group_rows(cell_words)]
        used = {id(word) for cell_words in inside.values() for word in cell_words}
        words = [word for word in words if id(word) not in used]
        tables.append(
            Table(
                *_bounds(cells),
                cells=cells,
                row_count=len(rows) - 1,
                col_widths=[b - a for a, b in zip(columns, columns[1:], strict=False)],
                ruled=True,
            )
        )
    return tables, words


def _merge_intervals(intervals: list[tuple[float, float]], gap: float) -> list[list[float]]:
    merged: list[list[float]] = []
    for start, end in sorted(intervals):
        if merged and start - merged[-1][1] < gap:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def _table_columns(band: list[list[Line]]) -> list[list[float]]:
    """Return the horizontal extent of each column shared by the rows of a table."""
    segments = [s for row in band for s in row]
    size = statistics.median(s.size for s in segments)
    if len(band) >= 4:
        # A gap that every one of several rows leaves open separates columns, even when it
        # is too narrow to stand out within a single row. The first row is left out: a
        # left-aligned heading over right-aligned numbers would bridge two columns.
        body = [(w.x0, w.x1) for row in band[1:] for s in row for w in s.words]
        return _merge_intervals(body, 0.5 * size)
    return _merge_intervals([(s.x0, s.x1) for s in segments], 0.5 * size)


def _assign_to_columns(row: list[Line], columns: list[list[float]]) -> dict[int, list[Word]]:
    """Distribute the words of one table row over the columns."""
    groups: list[list[Word]] = []
    for word in (w for segment in row for w in segment.words):
        if groups and word.x0 - groups[-1][-1].x1 <= 0.5 * word.style.size:
            groups[-1].append(word)
        else:
            groups.append([word])
    if len(groups) == len(columns):
        return dict(enumerate(groups))

    assigned: dict[int, list[Word]] = {}
    for word in (w for group in groups for w in group):
        center = (word.x0 + word.x1) / 2
        nearest = min(
            range(len(columns)),
            key=lambda i: max(columns[i][0] - center, center - columns[i][1], 0.0),
        )
        assigned.setdefault(nearest, []).append(word)
    return assigned


def _aligned_tables(rows: list[list[Line]]) -> tuple[list[Table], list[list[Line]]]:
    """Find tables without rulings: short texts in columns shared by consecutive rows."""
    tables: list[Table] = []
    rest: list[list[Line]] = []
    index = 0
    while index < len(rows):
        band = [rows[index]]
        columns = _merge_intervals([(s.x0, s.x1) for s in rows[index]], 0.0)
        if len(columns) >= 2:
            for row in rows[index + 1 :]:
                last = max(s.bottom for s in band[-1])
                size = max(s.size for s in row)
                candidate = _merge_intervals(
                    [(c[0], c[1]) for c in columns] + [(s.x0, s.x1) for s in row], 0.5 * size
                )
                if min(s.top for s in row) - last > 1.8 * size or len(candidate) < max(
                    2, len(columns) - 1
                ):
                    break
                band.append(row)
                columns = candidate
        # Text that continues below the table is not part of it.
        while len(band) > 1 and len(band[-1]) == 1:
            band.pop()

        segments = [s for row in band for s in row]
        average = sum(len(s.text) for s in segments) / len(segments)
        full_rows = sum(len(row) >= 2 for row in band)
        if full_rows < 2 or full_rows < 0.6 * len(band) or average > 25:
            rest.append(rows[index])
            index += 1
            continue

        columns = _table_columns(band)
        cells: list[Cell] = []
        for row_index, row in enumerate(band):
            for col_index, words in sorted(_assign_to_columns(row, columns).items()):
                cells.append(
                    Cell(
                        *_bounds(words),
                        row=row_index,
                        col=col_index,
                        row_span=1,
                        col_span=1,
                        lines=[_make_line(words)],
                    )
                )
        edges = [columns[0][0]]
        edges += [(a[1] + b[0]) / 2 for a, b in zip(columns, columns[1:], strict=False)]
        edges.append(columns[-1][1])
        tables.append(
            Table(
                *_bounds(segments),
                cells=cells,
                row_count=len(band),
                col_widths=[b - a for a, b in zip(edges, edges[1:], strict=False)],
                ruled=False,
            )
        )
        index += len(band)
    return tables, rest


# --------------------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------------------


def _is_inside(word: Word, box: Box) -> bool:
    return box.contains((word.x0 + word.x1) / 2, (word.top + word.bottom) / 2)


def _figure_regions(
    page: Any, tables: list[Table], words: list[Word], offset_x: float, offset_y: float
) -> list[tuple[Box, bool]]:
    """Group images and drawings into regions. The flag marks drawings that own their labels."""
    page_area = float(page.width) * float(page.height)
    items: list[tuple[Box, str]] = []
    for kind, objects in (
        ("image", page.images),
        ("curve", page.curves),
        ("line", page.lines),
        ("rect", page.rects),
    ):
        for obj in objects:
            box = Box(
                max(0.0, obj["x0"] - offset_x),
                max(0.0, obj["top"] - offset_y),
                min(float(page.width), obj["x1"] - offset_x),
                min(float(page.height), obj["bottom"] - offset_y),
            )
            if box.width < 0 or box.height < 0:
                continue
            if kind != "image" and box.width * box.height > 0.8 * page_area:
                continue  # page background or border
            x, y = (box.x0 + box.x1) / 2, (box.top + box.bottom) / 2
            if any(table.contains(x, y) for table in tables if table.ruled):
                continue
            items.append((box, kind))

    clusters: list[tuple[Box, list[str]]] = []
    for box, kind in items:
        kinds = [kind]
        merged = True
        while merged:
            merged = False
            for other in clusters:
                region = other[0]
                if (
                    box.x0 - 4 <= region.x1
                    and region.x0 - 4 <= box.x1
                    and box.top - 4 <= region.bottom
                    and region.top - 4 <= box.bottom
                ):
                    clusters.remove(other)
                    box = Box(*_bounds([box, region]))
                    kinds += other[1]
                    merged = True
                    break
        clusters.append((box, kinds))

    regions: list[tuple[Box, bool]] = []
    for box, kinds in clusters:
        if box.width < 10 or box.height < 10:
            continue
        if "image" in kinds:
            regions.append((box, False))
            continue
        covered = sum(
            w.width * w.height
            for w in words
            if _is_inside(w, box)
        )
        # A few shapes, or shapes filled with text, are decoration around normal text.
        if len(kinds) >= 8 and covered < 0.25 * box.width * box.height:
            regions.append((_include_labels(box, words), True))
    return regions


def _include_labels(region: Box, words: list[Word]) -> Box:
    """Extend a drawing over the short texts at its edges: tick labels, then axis titles."""
    labels = [s for row in _group_rows(words) for s in _split_row(row) if len(s.text) <= 25]
    for _ in range(2):
        near = [
            s
            for s in labels
            if s.x0 < region.x1 + 1.5 * s.size
            and s.x1 > region.x0 - 1.5 * s.size
            and s.top < region.bottom + s.size
            and s.bottom > region.top - 0.8 * s.size
        ]
        region = Box(*_bounds([region, *near]))
    return region


def encode_image(image: Image.Image) -> bytes:
    """Encode as PNG, or as JPEG when a photo would make the PNG too large."""
    rgb = image.convert("RGB")
    buffer = io.BytesIO()
    rgb.save(buffer, "PNG", optimize=False)
    if buffer.tell() > 300_000:
        photo = io.BytesIO()
        rgb.save(photo, "JPEG", quality=88)
        if photo.tell() < buffer.tell():
            return photo.getvalue()
    return buffer.getvalue()


class _Renderer:
    """Renders pages with or without their text."""

    def __init__(self, path: Path) -> None:
        with PDFIUM_LOCK:
            self._document = pdfium.PdfDocument(path)

    def close(self) -> None:
        with PDFIUM_LOCK:
            self._document.close()

    def render(self, index: int, with_text: bool) -> tuple[Image.Image, float]:
        with PDFIUM_LOCK:
            page = self._document[index]
            try:
                scale = min(RENDER_DPI / 72, MAX_RENDER_PIXELS / max(page.get_size()))
                if not with_text:
                    turned = page.get_rotation() in (90, 270)
                    for obj in page.get_objects(
                        filter=[pdfium_c.FPDF_PAGEOBJ_TEXT], max_depth=15
                    ):
                        matrix = obj.get_matrix()
                        if (abs(matrix.b) > abs(matrix.a)) != turned:
                            continue  # sideways text cannot be extracted, so keep it visible
                        pdfium_c.FPDFTextObj_SetTextRenderMode(
                            obj.raw, pdfium_c.FPDF_TEXTRENDERMODE_INVISIBLE
                        )
                return page.render(scale=scale).to_pil().convert("RGB"), scale
            finally:
                page.close()

    def text_is_invisible(self, index: int) -> bool:
        """True for scanned pages whose only text is a hidden OCR layer."""
        with PDFIUM_LOCK:
            page = self._document[index]
            try:
                modes = {
                    pdfium_c.FPDFTextObj_GetTextRenderMode(obj.raw)
                    for obj in page.get_objects(
                        filter=[pdfium_c.FPDF_PAGEOBJ_TEXT], max_depth=15
                    )
                }
            finally:
                page.close()
        return modes == {pdfium_c.FPDF_TEXTRENDERMODE_INVISIBLE}


# --------------------------------------------------------------------------------------
# Reading order and paragraphs
# --------------------------------------------------------------------------------------


def _free_intervals(boxes: list[Any], x0: float, x1: float) -> list[tuple[float, float]]:
    occupied = _merge_intervals([(b.x0, b.x1) for b in boxes], 0.0)
    edges = [x0] + [v for interval in occupied for v in interval] + [x1]
    return [(a, b) for a, b in zip(edges[::2], edges[1::2], strict=True) if b - a >= MIN_GUTTER]


def _bands(boxes: list[Any]) -> list[list[Any]]:
    """Split boxes at every horizontal gap."""
    bands: list[list[Any]] = []
    bottom = 0.0
    for box in sorted(boxes, key=lambda b: b.top):
        if bands and box.top < bottom - 0.3 * min(box.height, bands[-1][-1].height):
            bands[-1].append(box)
            bottom = max(bottom, box.bottom)
        else:
            bands.append([box])
            bottom = box.bottom
    return bands


Region = tuple[list[Any], float, float]


def _reading_order(boxes: list[Any], depth: int = 0) -> list[Region]:
    """Return groups of boxes in reading order, each with its column's left and right edge."""
    if not boxes:
        return []
    x0, _, x1, _ = _bounds(boxes)

    def region(group: list[Any]) -> Region:
        return sorted(group, key=lambda b: (b.top, b.x0)), x0, x1

    if len(boxes) == 1 or depth > 8:
        return [region(boxes)]
    bands = _bands(boxes)
    groups: list[Region] = []
    single: list[Any] = []
    index = 0
    while index < len(bands):
        free = _free_intervals(bands[index], x0, x1)
        end = index + 1
        while end < len(bands):
            following = _free_intervals(bands[end], x0, x1)
            shared = [
                (max(a[0], b[0]), min(a[1], b[1]))
                for a in free
                for b in following
                if min(a[1], b[1]) - max(a[0], b[0]) >= MIN_GUTTER
            ]
            if not shared:
                break
            free = shared
            end += 1

        split = None
        for start, stop in sorted(free, key=lambda f: f[0] - f[1]):
            middle = (start + stop) / 2
            run = bands[index:end]

            def sides(band: list[Any], middle: float = middle) -> tuple[bool, bool]:
                return any(b.x1 <= middle for b in band), any(b.x0 >= middle for b in band)

            # Lines before or after the columns that sit on one side only stay outside,
            # unless they directly continue into the right-hand column.
            first = 0
            while first < len(run) and not all(sides(run[first])):
                if sides(run[first]) == (False, True) and first + 1 < len(run):
                    gap = min(b.top for b in run[first + 1]) - max(b.bottom for b in run[first])
                    if gap < 0.8 * min(b.height for b in run[first]):
                        break
                first += 1
            last = len(run)
            while last > first and sides(run[last - 1]) == (True, False):
                previous_bottom = max(b.bottom for b in run[last - 2]) if last > 1 else 0.0
                top = min(b.top for b in run[last - 1])
                height = min(b.height for b in run[last - 1])
                if top - previous_bottom < 0.8 * height:
                    break
                last -= 1
            inner = [b for band in run[first:last] for b in band]
            left = [b for b in inner if b.x1 <= middle]
            right = [b for b in inner if b.x0 >= middle]

            def substantial(side: list[Any]) -> bool:
                return any(not isinstance(b, Line) for b in side) or len(_bands(side)) >= 3

            if left and right and substantial(left) and substantial(right):
                split = (first, last, left, right)
                break

        if split is None:
            single += bands[index]
            index += 1
            continue
        first, last, left, right = split
        single += [b for band in bands[index : index + first] for b in band]
        if single:
            groups.append(region(single))
            single = []
        groups += _reading_order(left, depth + 1)
        groups += _reading_order(right, depth + 1)
        index += last
    if single:
        groups.append(region(single))
    return groups


def _join_lines(lines: list[Line]) -> list[Run]:
    runs: list[Run] = []
    for line in lines:
        new_runs = line.runs()
        if runs and new_runs:
            before, after = runs[-1].text, new_runs[0].text
            if re.search(r"[a-z]-$", before) and after[:1].islower():
                runs[-1].text = before[:-1]
            elif not (_CJK_RE.match(before[-1:]) and _CJK_RE.match(after[:1])):
                runs[-1].text += " "
            if runs[-1].style == new_runs[0].style:
                runs[-1].text += new_runs[0].text
                new_runs = new_runs[1:]
        runs += new_runs
    return runs


def _alignment(lines: list[Line], x0: float, x1: float) -> str:
    left = [line.x0 - x0 for line in lines]
    right = [x1 - line.x1 for line in lines]
    if min(left) > 12 and all(abs(a - b) < 8 for a, b in zip(left, right, strict=True)):
        return "center"
    if min(left) > 40 and max(right) < 3:
        return "right"
    return "left"


def _wrap_edges(lines: list[Line], x1: float) -> list[float]:
    """Right edge at which the text around each line wraps.

    Text in a block narrower than its column wraps at the block's own edge, which shows
    as several lines ending close to it.
    """
    edges: list[float] = []
    start = 0
    for index in range(1, len(lines) + 1):
        if index < len(lines):
            line, previous = lines[index], lines[index - 1]
            if (
                0 < line.top - previous.top < 1.6 * line.size
                and abs(line.size - previous.size) < 1
            ):
                continue
        block = lines[start:index]
        left, _, right, _ = _bounds(block)
        full = sum(right - line.x1 < 0.15 * (right - left) for line in block[:-1])
        prose = sum(len(line.text) for line in block) >= 35 * len(block)
        wrapped = prose and len(block) >= 3 and full >= 0.5 * (len(block) - 1)
        edges += [right if wrapped else x1] * len(block)
        start = index
    return edges


def _paragraphs(lines: list[Line], x0: float, x1: float) -> Iterator[Paragraph]:
    pitches = [
        b.top - a.top
        for a, b in zip(lines, lines[1:], strict=False)
        if 0 < b.top - a.top < 3 * a.size
    ]
    typical = statistics.median_low(pitches) if len(pitches) >= 2 else 0.0

    groups: list[list[Line]] = []
    for line, wrap_edge in zip(lines, _wrap_edges(lines, x1), strict=True):
        if groups:
            previous = groups[-1][-1]
            pitch = line.top - previous.top
            limit = 1.2 * typical if 0 < typical < 2.2 * line.size else 1.5 * line.size
            fits_above = wrap_edge - previous.x1 > line.words[0].width + 0.4 * line.size
            first_words = groups[-1][0].words
            hanging = first_words[1].x0 if len(first_words) > 1 else first_words[0].x0
            starts_list = _MARKER_RE.match(line.words[0].text) is not None and len(line.words) > 1
            indented = (
                line.x0 - previous.x0 > 6 and abs(line.x0 - hanging) > 3
                if len(groups[-1]) == 1
                else abs(line.x0 - previous.x0) > 6
            )
            if (
                0 < pitch <= limit
                and abs(line.size - previous.size) < 1
                and not fits_above
                and not starts_list
                and not indented
            ):
                groups[-1].append(line)
                continue
        groups.append([line])

    for group in groups:
        runs = _join_lines(group)
        bullet = _BULLET_RE.match("".join(run.text for run in runs))
        if bullet:
            remaining = bullet.end()
            while runs and remaining >= len(runs[0].text):
                remaining -= len(runs.pop(0).text)
            if runs:
                runs[0].text = runs[0].text[remaining:]
        if not runs:
            continue
        pitch = (group[-1].top - group[0].top) / (len(group) - 1) if len(group) > 1 else 0.0
        yield Paragraph(
            *_bounds(group),
            runs=runs,
            line_count=len(group),
            line_pitch=pitch,
            align="left" if bullet else _alignment(group, x0, x1),
            bullet=bullet is not None,
        )


def _mark_headings(pages: list[PageLayout]) -> None:
    sizes: Counter[float] = Counter()
    paragraphs = [b for page in pages for b in page.blocks if isinstance(b, Paragraph)]
    for paragraph in paragraphs:
        for run in paragraph.runs:
            sizes[run.style.size] += len(run.text)
    if not sizes:
        return
    body = sizes.most_common(1)[0][0]
    for paragraph in paragraphs:
        if paragraph.bullet or paragraph.line_count > 3 or len(paragraph.text) > 200:
            continue
        ratio = paragraph.size / body
        bold = all(run.style.bold for run in paragraph.runs if run.text.strip())
        if ratio >= 1.6:
            paragraph.heading = 1
        elif ratio >= 1.25:
            paragraph.heading = 2
        elif ratio >= 1.1 and bold:
            paragraph.heading = 3


# --------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------


def analyze_pdf(
    path: Path, cancelled: threading.Event, *, mode: str = "document"
) -> DocumentLayout:
    """Analyze a PDF.

    ``mode`` selects what happens to graphics: "document" extracts them as figures,
    "slides" renders everything except text into a page background, and "tables"
    ignores them.
    """
    try:
        document = pdfplumber.open(path)
        page_count = len(document.pages)
    except Exception as err:
        if "Password" in repr(err) or "Encrypt" in repr(err):
            raise InputValidationError(
                "This PDF is password-protected. Unlock it first, then convert it."
            ) from err
        raise InputValidationError("The PDF is damaged and could not be read.") from err

    renderer: _Renderer | None = None
    layouts: list[PageLayout] = []
    scanned: list[int] = []
    sideways_pages: list[int] = []
    warnings: list[str] = []
    try:
        if page_count == 0:
            raise InputValidationError("The PDF contains no pages.")
        if page_count > settings.MAX_PAGES_PER_JOB:
            raise InputValidationError(
                f"The PDF has {page_count} pages; the limit is {settings.MAX_PAGES_PER_JOB}."
            )
        if mode != "tables":
            try:
                renderer = _Renderer(path)
            except pdfium.PdfiumError as err:
                raise InputValidationError("The PDF is damaged and could not be read.") from err

        for index, page in enumerate(document.pages):
            if cancelled.is_set():
                raise ConversionError("The conversion was cancelled.")
            offset_x, offset_y = float(page.bbox[0]), float(page.bbox[1])
            if page.cropbox != page.mediabox:
                # pdfplumber measures from the media box, PDFium renders the crop box.
                page = page.crop(page.cropbox, strict=False)
                offset_x, offset_y = float(page.bbox[0]), float(page.bbox[1])
            layout = PageLayout(index + 1, float(page.width), float(page.height), [])
            words, sideways = _extract_words(page, offset_x, offset_y)
            if not words and not sideways and page.images:
                scanned.append(index + 1)
            if sideways:
                sideways_pages.append(index + 1)
            if sideways > len(words) and mode == "document" and renderer is not None:
                image, _ = renderer.render(index, with_text=True)
                layout.blocks.append(
                    Figure(0.0, 0.0, layout.width, layout.height, encode_image(image))
                )
                layouts.append(layout)
                page.close()
                continue
            if mode != "slides":
                words += _drawn_bullets(page, words, offset_x, offset_y)

            tables, words = _ruled_tables(page, words, offset_x, offset_y)
            figures: list[Box] = []
            chart_labels: list[Word] = []
            if renderer is not None and mode == "slides":
                image, _ = renderer.render(index, with_text=False)
                if ImageChops.invert(image).getbbox() is not None:  # not entirely white
                    layout.background = encode_image(image)
                layout.invisible_text = bool(words) and renderer.text_is_invisible(index)
            elif renderer is None:
                # Keep chart labels out of the neighbouring table cells.
                for box, owns_labels in _figure_regions(page, tables, words, offset_x, offset_y):
                    if owns_labels:
                        chart_labels += [w for w in words if _is_inside(w, box)]
                        words = [w for w in words if not _is_inside(w, box)]
            else:
                regions = _figure_regions(page, tables, words, offset_x, offset_y)
                if words or tables:
                    # A picture behind the whole page would push the text off it.
                    area = layout.width * layout.height
                    kept = [r for r in regions if r[0].width * r[0].height < 0.8 * area]
                    if len(kept) < len(regions):
                        warnings.append(
                            f"background_omitted: The full-page background image on page "
                            f"{index + 1} was left out to keep the text editable."
                        )
                    regions = kept
                for owns_labels in (True, False):
                    selected = [box for box, flag in regions if flag is owns_labels]
                    if not selected:
                        continue
                    image, scale = renderer.render(index, with_text=owns_labels)
                    for box in selected:
                        crop = image.crop(
                            (
                                int(box.x0 * scale),
                                int(box.top * scale),
                                max(int(box.x1 * scale), int(box.x0 * scale) + 1),
                                max(int(box.bottom * scale), int(box.top * scale) + 1),
                            )
                        )
                        figures.append(
                            Figure(box.x0, box.top, box.x1, box.bottom, encode_image(crop))
                        )
                        if owns_labels:
                            words = [w for w in words if not _is_inside(w, box)]

            rows = [_split_row(row) for row in _group_rows(words)]
            aligned, rows = _aligned_tables(rows)
            tables += aligned
            lines = [segment for row in rows for segment in row]
            for group, x0, x1 in _reading_order([*lines, *tables, *figures]):
                pending: list[Line] = []
                for item in [*group, None]:
                    if isinstance(item, Line):
                        if pending and mode != "slides" and _same_row(pending[-1], item):
                            pending[-1] = _make_line(pending[-1].words + item.words)
                        else:
                            pending.append(item)
                        continue
                    layout.blocks += _paragraphs(pending, x0, x1)
                    pending = []
                    if item is not None:
                        layout.blocks.append(item)
            labels = [_make_line(row) for row in _group_rows(chart_labels)]
            layout.blocks += _paragraphs(labels, 0.0, layout.width)
            layouts.append(layout)
            page.close()
    finally:
        document.close()
        if renderer is not None:
            renderer.close()

    if scanned:
        warnings.append(SCANNED_WARNING.format(pages=", ".join(map(str, scanned))))
    if sideways_pages:
        warnings.append(
            f"sideways_text: Page(s) {', '.join(map(str, sideways_pages))} contain text that runs "
            "sideways and was not made editable. Use Rotate PDF first if a whole page is turned."
        )
    _mark_headings(layouts)
    return DocumentLayout(layouts, warnings)


def _same_row(left: Line, right: Line) -> bool:
    overlap = min(left.bottom, right.bottom) - max(left.top, right.top)
    return left.x1 <= right.x0 and overlap > 0.5 * min(left.height, right.height)
