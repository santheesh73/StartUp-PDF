"""Drawing on top of existing pages, as the reader sees them."""

import io
from collections.abc import Callable
from types import TracebackType

import pikepdf
from pikepdf import Array, Dictionary, Name, Page, Pdf
from reportlab.pdfgen.canvas import Canvas

from app.engines.pdf.pages import visual_matrix, visual_size

Drawing = Callable[[Canvas, float, float], None]
Placement = Callable[[Page, pikepdf.Object], None]


class Overlay:
    """Collects drawings for pages and adds them to the document.

    Each drawing gets a canvas with the displayed page size and its origin at the bottom
    left, so rotated pages need no special handling. The overlay file must stay open until
    the document is saved, so keep this object in a `with` block around the save.
    """

    def __init__(self, pdf: Pdf) -> None:
        self.pdf = pdf
        self._drawings: list[tuple[int, Drawing, Placement | None]] = []
        self._source: Pdf | None = None

    def __enter__(self) -> "Overlay":
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        if self._source is not None:
            self._source.close()

    def draw(self, index: int, drawing: Drawing) -> None:
        self._drawings.append((index, drawing, None))

    def annotate(
        self,
        index: int,
        drawing: Drawing,
        box: tuple[float, float, float, float],
        entries: dict[str, object],
    ) -> None:
        """Add an annotation that looks like the drawing.

        The box has displayed coordinates with the origin at the bottom left.
        """

        def place(page: Page, form: pikepdf.Object) -> None:
            matrix = visual_matrix(page)
            form.BBox = Array(round(v, 3) for v in box)
            form.Matrix = Array(matrix)
            annotation = Dictionary(
                Type=Name.Annot, Rect=Array(round(v, 3) for v in _transform(matrix, box)),
                F=4, P=page.obj, AP=Dictionary(N=form),
            )
            for key, value in entries.items():
                annotation[key] = value
            if "/Annots" not in page.obj:
                page.obj.Annots = Array()
            page.obj.Annots.append(self.pdf.make_indirect(annotation))

        self._drawings.append((index, drawing, place))

    def apply(self) -> None:
        if not self._drawings:
            return
        buffer = io.BytesIO()
        canvas = Canvas(buffer, pageCompression=1, invariant=1)
        for index, drawing, _ in self._drawings:
            width, height = visual_size(self.pdf.pages[index])
            canvas.setPageSize((width, height))
            drawing(canvas, width, height)
            canvas.showPage()
        canvas.save()
        self._source = pikepdf.open(buffer)
        for (index, _, place), drawn in zip(self._drawings, self._source.pages, strict=True):
            form = self.pdf.copy_foreign(drawn.as_form_xobject())
            page = self.pdf.pages[index]
            if place:
                place(page, form)
            else:
                place_form(page, form, visual_matrix(page))
        self._drawings = []


def _transform(
    matrix: tuple[float, ...], box: tuple[float, float, float, float]
) -> tuple[float, float, float, float]:
    a, b, c, d, e, f = matrix
    points = [
        (a * x + c * y + e, b * x + d * y + f) for x, y in ((box[0], box[1]), (box[2], box[3]))
    ]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def place_form(page: Page, form: pikepdf.Object, matrix: tuple[float, ...]) -> None:
    """Add a form XObject on top of the page without disturbing the page's own content."""
    own_resources(page)
    name = page.add_resource(form, Name.XObject, prefix="SPdf")
    numbers = " ".join(f"{v:.4f}" for v in matrix)
    page.contents_add(b"q\n", prepend=True)
    page.contents_add(f"\nQ\nq {numbers} cm {name} Do Q\n".encode())


def own_resources(page: Page) -> None:
    """Give the page its own copy of shared or inherited resources before changing them."""
    copy = pikepdf.Dictionary()
    for name, value in (page.resources or pikepdf.Dictionary()).items():
        copy[name] = (
            pikepdf.Dictionary(dict(value.items()))
            if isinstance(value, pikepdf.Dictionary) else value
        )
    page.obj.Resources = copy
