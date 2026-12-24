"""Comparing two PDFs by their text and by how their pages look."""

import difflib
import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from app.engines.intelligence.inspector import PdfDocumentInspectionService, PdfPageAnalysis
from app.engines.pdf.document import ToolError
from app.engines.pdf.images import Renderer
from app.engines.pdf.text import UNKNOWN, draw_text, text_width

DPI = 72
CELL = 12  # Changed areas are marked in squares of this many points


class ComparisonError(ToolError):
    """The documents could not be compared."""


@dataclass
class TextDiffChunk:
    diffType: str  # "equal", "added", "removed", "modified"
    oldText: str | None
    newText: str | None
    lineIndex: int


@dataclass
class DimensionDiff:
    hasDimensionChange: bool
    doc1Width: float
    doc1Height: float
    doc2Width: float
    doc2Height: float
    doc1Rotation: int
    doc2Rotation: int
    deltaWidth: float
    deltaHeight: float


@dataclass
class PageComparisonResult:
    pageNumberDoc1: int | None
    pageNumberDoc2: int | None
    status: str  # "identical", "modified", "added", "removed"
    similarityPercent: float
    textDifferencesCount: int
    textDiffs: list[TextDiffChunk]
    dimensionDiff: DimensionDiff
    hasImageCountChange: bool
    doc1ImageCount: int
    doc2ImageCount: int
    visualDifferencePercent: float = 0.0


@dataclass
class DocumentComparisonReport:
    doc1Filename: str
    doc2Filename: str
    doc1PageCount: int
    doc2PageCount: int
    doc1SizeBytes: int
    doc2SizeBytes: int
    identicalPagesCount: int
    modifiedPagesCount: int
    addedPagesCount: int
    removedPagesCount: int
    overallSimilarityPercent: float
    pages: list[PageComparisonResult]
    metadataDiffs: dict[str, dict[str, str | None]]
    summary: str


class PdfComparisonEngine:
    @staticmethod
    def compare_documents(
        doc1_bytes: bytes,
        doc2_bytes: bytes,
        doc1_filename: str = "Document 1",
        doc2_filename: str = "Document 2",
    ) -> DocumentComparisonReport:
        first = PdfDocumentInspectionService.inspect(doc1_bytes)
        second = PdfDocumentInspectionService.inspect(doc2_bytes)
        pages: list[PageComparisonResult] = []
        with Renderer(doc1_bytes) as one, Renderer(doc2_bytes) as two:
            for i, j in _pairs(
                [_fingerprint(one, i) for i in range(first.pageCount)],
                [_fingerprint(two, j) for j in range(second.pageCount)],
            ):
                a = first.pages[i] if i is not None else None
                b = second.pages[j] if j is not None else None
                if a and b:
                    share = _changed_share(one.image(a.pageNumber - 1, DPI),
                                           two.image(b.pageNumber - 1, DPI))
                    pages.append(_compare_page(
                        a, b, one.text(a.pageNumber - 1), two.text(b.pageNumber - 1), share
                    ))
                elif a:
                    pages.append(_single_page(a, "removed", one.text(a.pageNumber - 1)))
                elif b:
                    pages.append(_single_page(b, "added", two.text(b.pageNumber - 1)))

        counts = {s: sum(p.status == s for p in pages)
                  for s in ("identical", "modified", "added", "removed")}
        overall = round(sum(p.similarityPercent for p in pages) / len(pages), 1)
        if counts["identical"] == len(pages):
            summary = "The text and the appearance of both documents are identical."
        else:
            parts = [f"{n} page(s) {'unchanged' if s == 'identical' else s}"
                     for s, n in counts.items() if n]
            summary = f"{overall}% similar: {', '.join(parts)}."
        differing = {
            name: {"doc1": first.metadata.get(name), "doc2": second.metadata.get(name)}
            for name in sorted(first.metadata)
            if first.metadata.get(name) != second.metadata.get(name)
        }
        return DocumentComparisonReport(
            doc1Filename=doc1_filename,
            doc2Filename=doc2_filename,
            doc1PageCount=first.pageCount,
            doc2PageCount=second.pageCount,
            doc1SizeBytes=len(doc1_bytes),
            doc2SizeBytes=len(doc2_bytes),
            identicalPagesCount=counts["identical"],
            modifiedPagesCount=counts["modified"],
            addedPagesCount=counts["added"],
            removedPagesCount=counts["removed"],
            overallSimilarityPercent=overall,
            pages=pages,
            metadataDiffs=differing,
            summary=summary,
        )

    @staticmethod
    def generate_report_pdf(
        report: DocumentComparisonReport, doc1_bytes: bytes, doc2_bytes: bytes
    ) -> bytes:
        buffer = io.BytesIO()
        canvas = Canvas(buffer, pagesize=A4, pageCompression=1)
        canvas.setTitle("PDF comparison report")
        writer = _Writer(canvas)
        writer.line("PDF comparison report", 20, bold=True)
        writer.line(report.summary, 12)
        writer.gap(8)
        writer.line(f"{_title(1, report.doc1Filename)}: {report.doc1PageCount} page(s)")
        writer.line(f"{_title(2, report.doc2Filename)}: {report.doc2PageCount} page(s)")
        if report.metadataDiffs:
            writer.gap(8)
            writer.line("Different document information", 12, bold=True)
            for name, values in report.metadataDiffs.items():
                writer.line(f"{name}: {values['doc1'] or '-'}  →  {values['doc2'] or '-'}")
        with Renderer(doc1_bytes) as one, Renderer(doc2_bytes) as two:
            for page in report.pages:
                _report_page(writer, page, one, two)
        canvas.save()
        return buffer.getvalue()


def _title(number: int, filename: str) -> str:
    label = f"Document {number}"
    return label if filename == label else f"{label} ({filename})"


def _fingerprint(renderer: Renderer, index: int) -> str:
    image = renderer.image(index, 36)
    return hashlib.sha256(image.tobytes() + renderer.text(index).encode()).hexdigest()


def _pairs(first: list[str], second: list[str]) -> list[tuple[int | None, int | None]]:
    """Match pages, so that an inserted page does not make all later pages look changed."""
    pairs: list[tuple[int | None, int | None]] = []
    matcher = difflib.SequenceMatcher(None, first, second, autojunk=False)
    for _, i1, i2, j1, j2 in matcher.get_opcodes():
        for offset in range(max(i2 - i1, j2 - j1)):
            i, j = i1 + offset, j1 + offset
            pairs.append((i if i < i2 else None, j if j < j2 else None))
    return pairs


def _same_size(first: Image.Image, second: Image.Image) -> tuple[Image.Image, Image.Image]:
    size = (max(first.width, second.width), max(first.height, second.height))
    result = []
    for image in (first, second):
        canvas = Image.new("RGB", size, "white")
        canvas.paste(image, (0, 0))
        result.append(canvas)
    return result[0], result[1]


def _difference(first: Image.Image, second: Image.Image) -> Image.Image:
    first, second = _same_size(first, second)
    return ImageChops.difference(first, second).convert("L").point(
        [0] * 32 + [255] * 224
    )


def _changed_share(first: Image.Image, second: Image.Image) -> float:
    mask = _difference(first, second)
    changed = mask.histogram()[255]
    return changed / (mask.width * mask.height)


def _lines(text: str) -> list[str]:
    return [" ".join(line.split()) for line in text.splitlines() if line.strip()]


def _dimensions(a: PdfPageAnalysis | None, b: PdfPageAnalysis | None) -> DimensionDiff:
    width1, height1, turn1 = (a.width, a.height, a.rotation) if a else (0.0, 0.0, 0)
    width2, height2, turn2 = (b.width, b.height, b.rotation) if b else (0.0, 0.0, 0)
    dx, dy = round(width2 - width1, 2), round(height2 - height1, 2)
    return DimensionDiff(
        hasDimensionChange=abs(dx) > 0.5 or abs(dy) > 0.5 or turn1 != turn2,
        doc1Width=width1, doc1Height=height1, doc2Width=width2, doc2Height=height2,
        doc1Rotation=turn1, doc2Rotation=turn2, deltaWidth=dx, deltaHeight=dy,
    )


def _compare_page(
    a: PdfPageAnalysis, b: PdfPageAnalysis, text1: str, text2: str, share: float
) -> PageComparisonResult:
    lines1, lines2 = _lines(text1), _lines(text2)
    matcher = difflib.SequenceMatcher(None, lines1, lines2, autojunk=False)
    chunks: list[TextDiffChunk] = []
    count = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            chunks += [TextDiffChunk("equal", x, x, i1 + n + 1)
                       for n, x in enumerate(lines1[i1:i2])]
        elif tag == "replace":
            count += max(i2 - i1, j2 - j1)
            chunks.append(TextDiffChunk(
                "modified", "\n".join(lines1[i1:i2]), "\n".join(lines2[j1:j2]), i1 + 1
            ))
        else:
            count += (i2 - i1) + (j2 - j1)
            chunks += [TextDiffChunk("removed", x, None, i1 + 1) for x in lines1[i1:i2]]
            chunks += [TextDiffChunk("added", None, x, j1 + 1) for x in lines2[j1:j2]]
    size = _dimensions(a, b)
    identical = not count and share == 0 and not size.hasDimensionChange
    words = difflib.SequenceMatcher(
        None, " ".join(lines1).split(), " ".join(lines2).split(), autojunk=False
    ).ratio()
    similarity = 100.0 if identical else min(99.9, round(100 * min(words, 1 - share), 1))
    return PageComparisonResult(
        pageNumberDoc1=a.pageNumber,
        pageNumberDoc2=b.pageNumber,
        status="identical" if identical else "modified",
        similarityPercent=similarity,
        textDifferencesCount=count,
        textDiffs=chunks,
        dimensionDiff=size,
        hasImageCountChange=a.imageCount != b.imageCount,
        doc1ImageCount=a.imageCount,
        doc2ImageCount=b.imageCount,
        visualDifferencePercent=round(max(0.01, share * 100), 2) if share else 0.0,
    )


def _single_page(page: PdfPageAnalysis, status: str, text: str) -> PageComparisonResult:
    old = status == "removed"
    lines = _lines(text)
    return PageComparisonResult(
        pageNumberDoc1=page.pageNumber if old else None,
        pageNumberDoc2=None if old else page.pageNumber,
        status=status,
        similarityPercent=0.0,
        textDifferencesCount=len(lines),
        textDiffs=[TextDiffChunk(status, x if old else None, None if old else x, n)
                   for n, x in enumerate(lines, start=1)],
        dimensionDiff=_dimensions(page if old else None, None if old else page),
        hasImageCountChange=page.imageCount > 0,
        doc1ImageCount=page.imageCount if old else 0,
        doc2ImageCount=0 if old else page.imageCount,
        visualDifferencePercent=100.0,
    )


class _Writer:
    """Writes lines from top to bottom and starts new pages when needed."""

    LEFT, RIGHT, TOP, BOTTOM = 48.0, A4[0] - 48, A4[1] - 48, 48.0

    def __init__(self, canvas: Canvas) -> None:
        self.canvas = canvas
        self.y = self.TOP

    def new_page(self) -> None:
        self.canvas.showPage()
        self.y = self.TOP

    def gap(self, height: float) -> None:
        self.y -= height

    def need(self, height: float) -> None:
        if self.y - height < self.BOTTOM:
            self.new_page()

    def line(
        self, text: str, size: float = 10, bold: bool = False,
        colour: tuple[float, float, float] = (0, 0, 0),
    ) -> None:
        for part in _wrap(text, size, self.RIGHT - self.LEFT, bold):
            self.need(size * 1.4)
            self.y -= size * 1.4
            self.canvas.setFillColorRGB(*colour)
            draw_text(self.canvas, self.LEFT, self.y, part, size, bold=bold,
                      replacement=UNKNOWN)


def _wrap(text: str, size: float, width: float, bold: bool) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        while text_width(word, size, bold, UNKNOWN) > width:
            cut = len(word)
            while cut > 1 and text_width(word[:cut], size, bold, UNKNOWN) > width:
                cut -= max(1, cut // 10)
            lines += [current] if current else []
            current = ""
            lines.append(word[:cut])
            word = word[cut:]
        candidate = f"{current} {word}".strip()
        if current and text_width(candidate, size, bold, UNKNOWN) > width:
            lines.append(current)
            candidate = word
        current = candidate
    return [*lines, current] if current else lines


COLOURS = {"removed": (0.72, 0.1, 0.1), "added": (0.05, 0.45, 0.15)}


def _report_page(writer: _Writer, page: PageComparisonResult, one: Renderer, two: Renderer) -> None:
    title = {
        "identical": f"Page {page.pageNumberDoc1} and page {page.pageNumberDoc2}: identical",
        "modified": f"Page {page.pageNumberDoc1} and page {page.pageNumberDoc2}: changed",
        "added": f"Page {page.pageNumberDoc2} of document 2: added",
        "removed": f"Page {page.pageNumberDoc1} of document 1: removed",
    }[page.status]
    if page.status == "identical":
        writer.gap(10)
        writer.line(title, 12, bold=True)
        return
    writer.new_page()
    writer.line(title, 14, bold=True)
    if page.status == "modified":
        writer.line(
            f"{page.similarityPercent:g}% similar. {page.textDifferencesCount} different text "
            f"line(s). {page.visualDifferencePercent:g}% of the page looks different."
        )
    size = page.dimensionDiff
    if page.status == "modified" and size.hasDimensionChange:
        writer.line(
            f"Page size: {size.doc1Width:g} × {size.doc1Height:g}, turned {size.doc1Rotation}°"
            f"  →  {size.doc2Width:g} × {size.doc2Height:g}, turned {size.doc2Rotation}°"
        )
    writer.gap(6)
    _pictures(writer, page, one, two)
    changes = [c for c in page.textDiffs if c.diffType != "equal"]
    writer.gap(10)
    writer.line("Text differences" if changes else "The text is the same.", 12, bold=True)
    for chunk in changes:
        for line in (chunk.oldText or "").splitlines():
            writer.line(f"− {line}", colour=COLOURS["removed"])
        for line in (chunk.newText or "").splitlines():
            writer.line(f"+ {line}", colour=COLOURS["added"])


def _pictures(writer: _Writer, page: PageComparisonResult, one: Renderer, two: Renderer) -> None:
    first = one.image(page.pageNumberDoc1 - 1, DPI) if page.pageNumberDoc1 else None
    second = two.image(page.pageNumberDoc2 - 1, DPI) if page.pageNumberDoc2 else None
    if first and second:
        cells = _changed_cells(_difference(first, second))
        first, second = _same_size(first, second)
        for image in (first, second):
            draw = ImageDraw.Draw(image)
            for x0, y0, x1, y1 in cells:
                draw.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), outline=(220, 20, 20), width=2)
    room = (writer.RIGHT - writer.LEFT - 12) / 2
    images = [i for i in (first, second) if i]
    scale = min(room / max(i.width for i in images), 330 / max(i.height for i in images))
    height = max(i.height for i in images) * scale
    writer.need(height + 14)
    for picture, x in ((first, writer.LEFT), (second, writer.LEFT + room + 12)):
        if picture is None:
            continue
        width, tall = picture.width * scale, picture.height * scale
        bottom = writer.y - tall
        writer.canvas.drawImage(ImageReader(picture), x, bottom, width, tall)
        writer.canvas.setStrokeColorRGB(0.6, 0.6, 0.6)
        writer.canvas.setLineWidth(0.5)
        writer.canvas.rect(x, bottom, width, tall)
    writer.y -= height


def _changed_cells(mask: Image.Image) -> list[tuple[int, int, int, int]]:
    """Rectangles around the changed areas, joined along each row."""
    boxes: list[tuple[int, int, int, int]] = []
    for top in range(0, mask.height, CELL):
        row: tuple[int, int, int, int] | None = None
        for left in range(0, mask.width, CELL):
            box = (left, top, min(left + CELL, mask.width), min(top + CELL, mask.height))
            if not mask.crop(box).getbbox():
                continue
            if row and left - row[2] <= CELL:
                row = (row[0], top, box[2], box[3])
            else:
                boxes += [row] if row else []
                row = box
        boxes += [row] if row else []
    joined: list[tuple[int, int, int, int]] = []
    for box in boxes:  # Join rows that touch and have a similar extent
        for n, other in enumerate(joined):
            if other[3] == box[1] and other[0] < box[2] and box[0] < other[2]:
                joined[n] = (min(other[0], box[0]), other[1], max(other[2], box[2]), box[3])
                break
        else:
            joined.append(box)
    return joined
