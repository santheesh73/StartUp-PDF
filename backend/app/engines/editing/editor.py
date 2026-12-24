"""Adding text, images, shapes and annotations to PDF pages."""

import base64
import binascii
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pikepdf import Array, Dictionary, Name, Page, Pdf
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.pdf.document import ToolError, document_bytes, open_document
from app.engines.pdf.document import number as checked_number
from app.engines.pdf.images import Renderer, decode_image
from app.engines.pdf.overlay import Overlay
from app.engines.pdf.pages import visual_matrix, visual_size
from app.engines.pdf.replace import occurrences, replace_text
from app.engines.pdf.text import draw_text, is_visible, text_width

MAX_OPERATIONS = 1000
MAX_POINTS = 20000
SHAPES = ("rectangle", "rect", "ellipse", "circle", "line", "arrow", "freehand", "ink")
MARKUP = {"highlight": "Highlight", "underline": "Underline", "strikeout": "StrikeOut"}
Operation = dict[str, Any]
Box = tuple[float, float, float, float]
Paint = Callable[[Canvas], None]


class PdfEditError(ToolError):
    """An edit operation has a wrong value."""

    default_code = "INVALID_PARAMETERS"


@dataclass
class EditResult:
    outputBytes: bytes
    pageCount: int
    appliedOperationsCount: int
    overlayOperationsCount: int
    nativeOperationsCount: int
    annotationsAddedCount: int
    warnings: list[str] = field(default_factory=list)


class PdfEditingEngine:
    @classmethod
    def assess_editability(cls, content: bytes, page_number: int = 1) -> dict[str, Any]:
        """What can be edited on this page."""
        document = PdfDocumentInspectionService.inspect(content)
        if document.isEncrypted:
            raise PdfEditError("Unlock the document first.", "PASSWORD_REQUIRED")
        if page_number < 1 or page_number > document.pageCount:
            raise PdfEditError(
                f"Page number {page_number} out of bounds (1..{document.pageCount})."
            )
        page = document.pages[page_number - 1]
        return {
            "pageNumber": page_number,
            "hasExtractableText": page.hasExtractableText,
            "appearsScanned": page.appearsScanned,
            "nativeTextReflowSupported": False,
            "nativeExactTextReplaceSupported": page.hasExtractableText,
            "overlayEditingSupported": True,
            "limitationNote": (
                "A PDF stores text at fixed positions, so text does not move when you change it. "
                "New text, shapes, images and annotations are placed on top of the page. Existing "
                "words can be replaced only if the document stores them in a simple way."
            ),
        }

    @classmethod
    def apply_edits(
        cls,
        content: bytes,
        operations: list[Operation],
        *,
        image_resolver: Callable[[str], bytes] | None = None,
    ) -> EditResult:
        """Apply the operations in their order. Text is replaced first."""
        if not isinstance(operations, list) or not operations:
            raise PdfEditError("No edit operations supplied.")
        if len(operations) > MAX_OPERATIONS:
            raise PdfEditError(f"At most {MAX_OPERATIONS} edit operations are allowed.")
        overlays = native = annotations = 0
        replaced: dict[int, list[tuple[str, str]]] = {}
        with open_document(content) as pdf, Overlay(pdf) as overlay:
            for position, operation in enumerate(operations, start=1):
                if not isinstance(operation, dict):
                    raise PdfEditError(f"Operation {position} is not an object.")
                kind = str(operation.get("type") or "").strip().lower()
                index = _page_index(pdf, operation, position)
                page = pdf.pages[index]
                sheet = _Sheet(page, operation)
                if kind == "replace_text":
                    old = str(operation.get("searchText") or "")
                    new = str(operation.get("replaceText") or "")
                    if not old.strip():
                        raise PdfEditError("replace_text needs a 'searchText'.")
                    replace_text(pdf, page, old, new)
                    replaced.setdefault(index, []).append((old, new))
                    native += 1
                elif kind in ("add_text", "text"):
                    overlay.draw(index, _on_canvas(_text(operation, sheet)))
                    overlays += 1
                elif kind in ("add_image", "image"):
                    overlay.draw(index, _on_canvas(_image(operation, sheet, image_resolver)))
                    overlays += 1
                elif kind in SHAPES:
                    paint, box, subtype, extra = _shape(kind, operation, sheet)
                    if operation.get("asAnnotation") or kind in ("freehand", "ink"):
                        overlay.annotate(index, _on_canvas(paint), box, {
                            "/Subtype": Name(f"/{subtype}"),
                            "/C": Array(sheet.colour("strokeColor", "color").rgb()),
                            "/CA": sheet.opacity(1.0), **extra,
                        })
                        annotations += 1
                    else:
                        overlay.draw(index, _on_canvas(paint))
                    overlays += 1
                elif kind in MARKUP:
                    paint, box, colour = _markup(kind, operation, sheet)
                    overlay.annotate(index, _on_canvas(paint), box, {
                        "/Subtype": Name(f"/{MARKUP[kind]}"),
                        "/C": Array(colour.rgb()),
                        "/QuadPoints": Array(sheet.quad(box)),
                    })
                    overlays += 1
                    annotations += 1
                else:
                    raise PdfEditError(f"Unsupported edit operation type: '{kind[:40]}'.")
            overlay.apply()
            pages = len(pdf.pages)
            output = document_bytes(pdf)
        _check_replacements(content, output, replaced)
        return EditResult(
            outputBytes=output,
            pageCount=pages,
            appliedOperationsCount=overlays + native,
            overlayOperationsCount=overlays,
            nativeOperationsCount=native,
            annotationsAddedCount=annotations,
        )


def _on_canvas(paint: Paint) -> Callable[[Canvas, float, float], None]:
    def drawing(canvas: Canvas, width: float, height: float) -> None:
        canvas.saveState()
        paint(canvas)
        canvas.restoreState()

    return drawing


def _page_index(pdf: Pdf, operation: Operation, position: int) -> int:
    value = operation.get("pageNumber", operation.get("page", 1))
    pages = len(pdf.pages)
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= pages:
        raise PdfEditError(
            f"Operation {position} has an invalid page number (the document has {pages} pages)."
        )
    return value - 1


def _check_replacements(
    before: bytes, after: bytes, replaced: dict[int, list[tuple[str, str]]]
) -> None:
    """Read the result with PDFium, which must see the new words."""
    if not replaced:
        return
    with Renderer(before) as old_file, Renderer(after) as new_file:
        for index, pairs in replaced.items():
            was, now = old_file.text(index), new_file.text(index)
            for old, new in pairs:
                gone = old in new or occurrences(now, old) < max(1, occurrences(was, old))
                if not gone or (new.strip() and not occurrences(now, new)):
                    raise ToolError(
                        "The text could not be replaced reliably on this page.",
                        "TEXT_NOT_REPLACEABLE",
                    )


class _Sheet:
    """Reads the values of one operation. Results have their origin at the bottom left."""

    def __init__(self, page: Page, operation: Operation) -> None:
        self.page = page
        self.operation = operation
        self.width, self.height = visual_size(page)
        self.from_bottom = operation.get("coordinateSpace") == "pdf_bottom_left"

    def value(self, name: str, default: float, low: float, high: float) -> float:
        return checked_number(self.operation, name, default, low, high)

    def point(self, x: float, y: float) -> tuple[float, float]:
        if not (-1 <= x <= self.width + 1 and -1 <= y <= self.height + 1):
            raise PdfEditError(
                f"The position is outside of the page ({self.width:g} x {self.height:g} points)."
            )
        return x, y if self.from_bottom else self.height - y

    def corner(self) -> tuple[float, float]:
        return self.value("x", 50, -1, 20000), self.value("y", 50, -1, 20000)

    def box(self, width: float, height: float) -> Box:
        x, y = self.corner()
        width = self.value("width", width, 0, 20000)
        height = self.value("height", height, 0, 20000)
        if width <= 0 or height <= 0:
            raise PdfEditError("Width and height must be positive.")
        return self.sized(x, y, width, height)

    def sized(self, x: float, y: float, width: float, height: float) -> Box:
        x, y = self.point(x, y)
        bottom = y if self.from_bottom else y - height
        return x, bottom, x + width, bottom + height

    def opacity(self, default: float) -> float:
        return self.value("opacity", default, 0.05, 1)

    def colour(self, *names: str, default: str = "#1D4ED8") -> Color:
        given = next((self.operation[n] for n in names if self.operation.get(n)), default)
        try:
            text = str(given).strip().lstrip("#")
            if len(text) == 3:
                text = "".join(c * 2 for c in text)
            if len(text) != 6:
                raise ValueError
            return HexColor(int(text, 16))
        except ValueError as err:
            raise PdfEditError("Colours must look like #1D4ED8.") from err

    def quad(self, box: Box) -> list[float]:
        a, b, c, d, e, f = visual_matrix(self.page)
        x0, y0, x1, y1 = box
        numbers = []
        for x, y in ((x0, y1), (x1, y1), (x0, y0), (x1, y0)):
            numbers += [round(a * x + c * y + e, 3), round(b * x + d * y + f, 3)]
        return numbers


def _text(operation: Operation, sheet: _Sheet) -> Paint:
    text = str(operation.get("text") or "")
    if not is_visible(text):
        raise PdfEditError("The text to add is empty.")
    if len(text) > 20000:
        raise PdfEditError("The text to add is too long.")
    size = sheet.value("fontSize", 14, 1, 200)
    variant = str(operation.get("fontVariant") or "")
    bold = bool(operation.get("bold")) or "bold" in variant
    italic = bool(operation.get("italic")) or "italic" in variant
    align = str(operation.get("align") or operation.get("alignment") or "left").lower()
    if align not in ("left", "center", "right"):
        raise PdfEditError("'align' must be left, center or right.")
    width = sheet.value("width", 0, 0, 20000)
    colour, opacity = sheet.colour("color", default="#0F172A"), sheet.opacity(1.0)
    x, y = sheet.point(*sheet.corner())
    first = y if sheet.from_bottom else y - size
    lines = [
        (line, text_width(line, size, bold) if line.strip() else 0.0)
        for line in text.splitlines()
    ]

    def paint(canvas: Canvas) -> None:
        canvas.setFillColor(colour)
        canvas.setFillAlpha(opacity)
        for row, (line, length) in enumerate(lines):
            shift = {"left": 0.0, "center": (width - length) / 2, "right": width - length}[align]
            left = max(0.0, min(sheet.width - 4, x + shift))
            if line.strip():
                draw_text(canvas, left, first - row * size * 1.25, line, size,
                          bold=bold, italic=italic)

    return paint


def _image(
    operation: Operation, sheet: _Sheet, resolver: Callable[[str], bytes] | None
) -> Paint:
    data = _image_bytes(operation, resolver)
    image, _ = decode_image(data, keep_transparency=True)
    ratio = image.width / image.height
    given_width, given_height = operation.get("width"), operation.get("height")
    width = sheet.value("width", min(image.width, sheet.width / 2), 0, 20000)
    height = sheet.value("height", width / ratio, 0, 20000)
    if given_width is None and given_height is not None:
        width = height * ratio
    elif operation.get("preserveAspectRatio", True):
        height = width / ratio
    if width <= 0 or height <= 0:
        raise PdfEditError("Width and height must be positive.")
    x0, y0, _, _ = sheet.sized(*sheet.corner(), width, height)
    opacity = sheet.opacity(1.0)

    def paint(canvas: Canvas) -> None:
        canvas.setFillAlpha(opacity)
        canvas.drawImage(ImageReader(image), x0, y0, width, height, mask="auto")

    return paint


def _image_bytes(operation: Operation, resolver: Callable[[str], bytes] | None) -> bytes:
    if isinstance(operation.get("imageBytes"), bytes):
        return bytes(operation["imageBytes"])
    if operation.get("imageBase64"):
        text = str(operation["imageBase64"])
        if text.startswith("data:"):
            text = text.split(",", 1)[-1]
        try:
            return base64.b64decode(text, validate=True)
        except (binascii.Error, ValueError) as err:
            raise PdfEditError("The image cannot be read.") from err
    if operation.get("imageFileId") and resolver:
        return resolver(str(operation["imageFileId"]))
    raise PdfEditError("Add the image as 'imageBase64'.")


def _shape(
    kind: str, operation: Operation, sheet: _Sheet
) -> tuple[Paint, Box, str, dict[str, object]]:
    stroke = sheet.colour("strokeColor", "color")
    fill = sheet.colour("fillColor") if operation.get("fillColor") else None
    name = "strokeWidth" if operation.get("strokeWidth") is not None else "lineWidth"
    thickness = max(0.5, min(32.0, sheet.value(name, 2, 0, 1000)))
    opacity = sheet.opacity(1.0)

    def pen(canvas: Canvas) -> None:
        canvas.setStrokeColor(stroke)
        canvas.setLineWidth(thickness)
        canvas.setLineCap(1)
        canvas.setLineJoin(1)
        canvas.setStrokeAlpha(opacity)
        canvas.setFillAlpha(opacity)
        if fill:
            canvas.setFillColor(fill)

    border: dict[str, object] = {"/BS": Dictionary(W=thickness)}
    if fill:
        border["/IC"] = Array(fill.rgb())

    if kind in ("rectangle", "rect"):
        box = sheet.box(120, 80)

        def rectangle(canvas: Canvas) -> None:
            pen(canvas)
            canvas.setLineJoin(0)
            canvas.rect(box[0], box[1], box[2] - box[0], box[3] - box[1], fill=int(bool(fill)))

        return rectangle, _grow(box, thickness), "Square", border

    if kind in ("ellipse", "circle"):
        width = sheet.value("width", 100, 0, 20000)
        box = sheet.box(100, width if kind == "circle" else 100)

        def ellipse(canvas: Canvas) -> None:
            pen(canvas)
            canvas.ellipse(*box, fill=int(bool(fill)))

        return ellipse, _grow(box, thickness), "Circle", border

    if kind in ("line", "arrow"):
        x1 = sheet.value("x1" if "x1" in operation else "x", 50, -1, 20000)
        y1 = sheet.value("y1" if "y1" in operation else "y", 50, -1, 20000)
        x2 = sheet.value("x2", x1 + sheet.value("width", 120, -20000, 20000), -1, 20000)
        y2 = sheet.value("y2", y1 + sheet.value("height", 40, -20000, 20000), -1, 20000)
        start, end = sheet.point(x1, y1), sheet.point(x2, y2)
        points = [start, end]
        heads: list[tuple[float, float]] = []
        if kind == "arrow":
            angle = math.atan2(end[1] - start[1], end[0] - start[0])
            length = max(8.0, thickness * 4)
            heads = [
                (end[0] + length * math.cos(angle + turn), end[1] + length * math.sin(angle + turn))
                for turn in (math.pi * 0.82, -math.pi * 0.82)
            ]

        def line(canvas: Canvas) -> None:
            pen(canvas)
            canvas.line(*start, *end)
            for head in heads:
                canvas.line(*end, *head)

        extra = {**border, "/L": Array([*sheet.quad((*start, *end))[4:6],
                                        *sheet.quad((*start, *end))[2:4]])}
        return line, _around([*points, *heads], thickness), "Line", extra

    given = operation.get("points")
    if not isinstance(given, list) or not 2 <= len(given) <= MAX_POINTS:
        raise PdfEditError("A drawing needs at least 2 [x, y] points.")
    try:
        points = [sheet.point(float(p[0]), float(p[1])) for p in given]
    except (TypeError, ValueError, IndexError, KeyError) as err:
        if isinstance(err, PdfEditError):
            raise
        raise PdfEditError("Points must look like [x, y].") from err

    def freehand(canvas: Canvas) -> None:
        pen(canvas)
        path = canvas.beginPath()
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
        canvas.drawPath(path)

    ink = [v for x, y in points for v in sheet.quad((x, y, x, y))[:2]]
    return freehand, _around(points, thickness), "Ink", {**border, "/InkList": Array([Array(ink)])}


def _grow(box: Box, by: float) -> Box:
    return box[0] - by, box[1] - by, box[2] + by, box[3] + by


def _around(points: list[tuple[float, float]], by: float) -> Box:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return _grow((min(xs), min(ys), max(xs), max(ys)), by)


def _markup(kind: str, operation: Operation, sheet: _Sheet) -> tuple[Paint, Box, Color]:
    box = sheet.box(140, 18)
    colour = sheet.colour("color", default="#FACC15" if kind == "highlight" else "#EF4444")
    opacity = sheet.opacity(0.35 if kind == "highlight" else 1.0)

    def paint(canvas: Canvas) -> None:
        canvas.setFillColor(colour)
        canvas.setFillAlpha(opacity)
        x0, y0, x1, y1 = box
        if kind == "highlight":
            canvas.rect(x0, y0, x1 - x0, y1 - y0, stroke=0, fill=1)
        else:
            middle = y0 + 0.75 if kind == "underline" else (y0 + y1) / 2
            canvas.rect(x0, middle - 0.75, x1 - x0, 1.5, stroke=0, fill=1)

    return paint, box, colour


