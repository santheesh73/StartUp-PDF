"""Pictures of form fields, so that every program shows the filled values."""

import io
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any

import pikepdf
from pikepdf import Array, Dictionary, Pdf
from reportlab.lib.colors import CMYKColor, Color, black
from reportlab.pdfgen.canvas import Canvas

from app.engines.pdf.text import draw_text, text_width, wrap_text

Paint = Callable[[Canvas, float, float], None]
LINE = 1.2


@dataclass(frozen=True)
class Look:
    style: str = ""  # The /DA entry, for example "/Helv 12 Tf 0 g"
    align: int = 0  # 0 left, 1 center, 2 right
    multiline: bool = False
    hidden: bool = False
    cells: int = 0
    options: list[str] = field(default_factory=list)


class Appearances:
    """Collects drawings and stores them as the normal appearance of their fields.

    Keep this object open until the document is saved.
    """

    def __init__(self, pdf: Pdf) -> None:
        self.pdf = pdf
        self._items: list[tuple[Any, str | None, float, float, Paint]] = []
        self._source: Pdf | None = None

    def __enter__(self) -> "Appearances":
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        if self._source is not None:
            self._source.close()

    def button(self, widget: Any, state: str, round_shape: bool) -> None:
        def mark(canvas: Canvas, width: float, height: float) -> None:
            _frame(canvas, widget, width, height, round_shape)
            size = min(width, height)
            canvas.setFillColor(black)
            canvas.setStrokeColor(black)
            if round_shape:
                canvas.circle(width / 2, height / 2, size * 0.25, stroke=0, fill=1)
                return
            canvas.setLineWidth(max(1, size * 0.12))
            canvas.translate((width - size) / 2, (height - size) / 2)
            canvas.line(size * 0.22, size * 0.5, size * 0.42, size * 0.26)
            canvas.line(size * 0.42, size * 0.26, size * 0.78, size * 0.76)

        def empty(canvas: Canvas, width: float, height: float) -> None:
            _frame(canvas, widget, width, height, round_shape)

        self._add(widget, state, mark)
        self._add(widget, "Off", empty)

    def text(self, widget: Any, text: str, look: Look) -> None:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        if look.hidden:
            text = "*" * len(text)
        size, colour, bold = _style(look.style)
        text_width(text.replace("\n", " "), 10, bold)  # Fails for characters without a glyph

        def paint(canvas: Canvas, width: float, height: float) -> None:
            _frame(canvas, widget, width, height, False)
            inset = max(2.0, 2 * _border(widget))
            clip = canvas.beginPath()
            clip.rect(1, 1, width - 2, height - 2)
            canvas.clipPath(clip, stroke=0, fill=0)
            canvas.setFillColor(colour)
            room = max(1.0, width - 2 * inset)
            if look.options:
                _list(canvas, look.options, text, size or 10, inset, width, height)
            elif look.cells:
                points = size or min(12.0, height * 0.7)
                cell = width / look.cells
                for number, char in enumerate(text):
                    left = cell * number + (cell - text_width(char, points, bold)) / 2
                    draw_text(canvas, left, _middle(height, points), char, points, bold=bold)
            elif look.multiline:
                points, lines = _paragraphs(text, size, room, height - 2 * inset, bold)
                y = height - inset - points
                for line in lines:
                    left = _left(line, points, bold, look.align, inset, room)
                    draw_text(canvas, left, y, line, points, bold=bold)
                    y -= points * LINE
            else:
                line = " ".join(text.split("\n"))
                points = size or min(12.0, height * 0.7)
                if not size:
                    points *= min(1.0, room / max(1.0, text_width(line, points, bold)))
                left = _left(line, points, bold, look.align, inset, room)
                draw_text(canvas, left, _middle(height, points), line, points, bold=bold)

        self._add(widget, None, paint)

    def _add(self, widget: Any, state: str | None, paint: Paint) -> None:
        x0, y0, x1, y1 = (float(v) for v in widget["/Rect"])
        self._items.append((widget, state, abs(x1 - x0), abs(y1 - y0), paint))

    def apply(self) -> None:
        if not self._items:
            return
        buffer = io.BytesIO()
        canvas = Canvas(buffer, pageCompression=1, invariant=1)
        for widget, _, width, height, paint in self._items:
            if _turn(widget) in (90, 270):
                width, height = height, width
            canvas.setPageSize((max(width, 1), max(height, 1)))
            canvas.saveState()
            paint(canvas, width, height)
            canvas.restoreState()
            canvas.showPage()
        canvas.save()
        self._source = pikepdf.open(buffer)
        for (widget, state, width, height, _), drawn in zip(
            self._items, self._source.pages, strict=True
        ):
            form = self.pdf.copy_foreign(drawn.as_form_xobject())
            form.Matrix = Array({
                90: (0, 1, -1, 0, width, 0),
                180: (-1, 0, 0, -1, width, height),
                270: (0, -1, 1, 0, 0, height),
            }.get(_turn(widget), (1, 0, 0, 1, 0, 0)))
            if state is None:
                widget.AP = Dictionary(N=form)
                continue
            looks = widget.get("/AP")
            normal = looks.get("/N") if isinstance(looks, Dictionary) else None
            if not isinstance(normal, Dictionary) or isinstance(normal, pikepdf.Stream):
                widget.AP = Dictionary(N=Dictionary())
            widget.AP.N[f"/{state}"] = form
        self._items = []


def _details(widget: Any) -> Any:
    details = widget.get("/MK")
    return details if isinstance(details, Dictionary) else Dictionary()


def _turn(widget: Any) -> int:
    return int(_details(widget).get("/R", 0)) % 360


def _border(widget: Any) -> float:
    if "/BC" not in _details(widget):
        return 0.0
    style = widget.get("/BS")
    return float(style.get("/W", 1)) if isinstance(style, Dictionary) else 1.0


def _colour(numbers: list[float]) -> Color | None:
    if len(numbers) == 1:
        return Color(numbers[0], numbers[0], numbers[0])
    if len(numbers) == 3:
        return Color(*numbers)
    if len(numbers) == 4:
        cyan, magenta, yellow, key = numbers
        return CMYKColor(cyan, magenta, yellow, key)
    return None


def _frame(canvas: Canvas, widget: Any, width: float, height: float, round_shape: bool) -> None:
    details, thickness = _details(widget), _border(widget)
    back = _colour([float(v) for v in details.get("/BG", [])])
    edge = _colour([float(v) for v in details.get("/BC", [])]) if thickness else None
    canvas.saveState()
    if back:
        canvas.setFillColor(back)
    if edge:
        canvas.setStrokeColor(edge)
        canvas.setLineWidth(thickness)
    stroke, fill = int(bool(edge)), int(bool(back))
    if stroke or fill:
        if round_shape:
            radius = (min(width, height) - thickness) / 2
            canvas.circle(width / 2, height / 2, radius, stroke, fill)
        else:
            half = thickness / 2
            canvas.rect(half, half, width - thickness, height - thickness, stroke, fill)
    canvas.restoreState()


def _style(text: str) -> tuple[float, Color, bool]:
    size, colour, bold = 0.0, black, False
    stack: list[str] = []
    for token in text.split():
        numbers = [_float(v) for v in stack]
        if token == "Tf" and len(stack) >= 2:
            size, bold = max(0.0, numbers[-1]), "bo" in stack[-2].lower()
        elif token in ("g", "rg", "k"):
            count = {"g": 1, "rg": 3, "k": 4}[token]
            colour = _colour(numbers[-count:]) or colour
        else:
            stack.append(token)
            continue
        stack = []
    return min(size, 200.0), colour, bold


def _float(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        return 0.0
    return value if math.isfinite(value) else 0.0


def _middle(height: float, size: float) -> float:
    return (height - size) / 2 + size * 0.24


def _left(
    line: str, size: float, bold: bool, align: int, inset: float, room: float
) -> float:
    spare = room - (text_width(line, size, bold) if line.strip() else 0)
    return inset + {1: spare / 2, 2: spare}.get(align, 0.0)


def _paragraphs(
    text: str, size: float, width: float, height: float, bold: bool
) -> tuple[float, list[str]]:
    points = size or 12.0
    while True:
        lines = [part for row in text.split("\n") for part in wrap_text(row, points, width, bold)
                 or [""]]
        if size or points <= 4 or len(lines) * points * LINE <= height:
            return points, lines
        points -= 1


def _list(
    canvas: Canvas, options: list[str], chosen: str, size: float, inset: float,
    width: float, height: float,
) -> None:
    fitting = max(1, int((height - 2) / (size * LINE)))
    start = max(0, options.index(chosen) - fitting + 1) if chosen in options else 0
    y = height - inset - size
    for option in options[start:]:
        if option == chosen:
            canvas.saveState()
            canvas.setFillColorRGB(0.6, 0.75, 0.95)
            canvas.rect(1, y - size * 0.3, width - 2, size * LINE, stroke=0, fill=1)
            canvas.restoreState()
        if option.strip():
            draw_text(canvas, inset, y, option, size)
        y -= size * LINE
