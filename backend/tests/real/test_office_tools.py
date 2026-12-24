"""Word, PowerPoint and Excel to and from PDF, on documents made by the Office libraries."""

import io
import re
import subprocess
import threading
import time
import zipfile
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import numpy as np
import pikepdf
import pypdfium2 as pdfium
import pytest
from docx import Document
from docx.shared import RGBColor
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from app.core.config import settings
from app.engines.isolation import Cancelled, run_isolated
from app.engines.office import libreoffice
from app.engines.office import package as office_package
from app.engines.office.excel import parse_number
from app.engines.office.package import (
    EXCEL,
    OLE_MAGIC,
    WORD,
    inspect_office_file,
    sanitize_package,
)
from app.engines.office.reading import open_for_layout
from app.engines.pdf.document import ToolError
from tests.fixtures.real import real
from tests.fixtures.real.generate import TAMIL
from tests.real.helpers import assert_valid_output, render, run, run_tool

IMAGE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
RED = (255, 0, 0)


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


def convert(tool_id: str, source: Path, output: Path, **parameters: Any) -> dict[str, Any]:
    result = run_tool(tool_id, source, output, **parameters)
    if tool_id.endswith("-to-pdf"):
        assert_valid_output(output, result["pageCount"])
    return result


def fails(code: str) -> Any:
    return pytest.raises(ToolError, check=lambda err: err.code == code)


def pdf_text(path: Path) -> str:
    document = pdfium.PdfDocument(path)
    try:
        return "\n".join(page.get_textpage().get_text_bounded() for page in document)
    finally:
        document.close()


def count_pixels(path: Path, matches: Callable[[tuple[int, ...]], bool], page: int = 0) -> int:
    document = pdfium.PdfDocument(path)
    try:
        image = document[page].render(scale=0.5).to_pil().convert("RGB")
    finally:
        document.close()
    return sum(count for count, color in image.getcolors(1 << 24) if matches(color))


def is_red(color: tuple[int, ...]) -> bool:
    return color[0] > 200 and color[1] < 60 and color[2] < 60


def red_png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (120, 80), RED).save(buffer, "PNG")
    return buffer.getvalue()


def make_pdf(path: Path, *contents: str, size: tuple[int, int] = (612, 792)) -> Path:
    """Write a PDF with one page per content stream. Fonts: F1 regular, F2 bold."""
    kids = " ".join(f"{5 + 2 * i} 0 R" for i in range(len(contents)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Count {len(contents)} /Kids [{kids}] >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    for index, content in enumerate(contents):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {size[0]} {size[1]}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {6 + 2 * index} 0 R >>"
        )
        objects.append(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")
    data = b"%PDF-1.7\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(data)
    data += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    data += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    path.write_bytes(data)
    return path


def text_at(x: float, y: float, text: str, size: float = 11, font: str = "F1") -> str:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return f"BT /{font} {size} Tf 1 0 0 1 {x} {y} Tm ({escaped}) Tj ET\n"


def grid(x_edges: list[float], y_edges: list[float]) -> str:
    lines = [f"{x} {y_edges[0]} m {x} {y_edges[-1]} l S\n" for x in x_edges]
    lines += [f"{x_edges[0]} {y} m {x_edges[-1]} {y} l S\n" for y in y_edges]
    return "".join(lines)


def rewrite_zip(source: Path, target: Path, changes: dict[str, Any]) -> Path:
    """Copy a zip; ``changes`` maps names to new bytes or to functions of the old bytes."""
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(target, "w") as dst:
        remaining = dict(changes)
        for entry in src.infolist():
            data = src.read(entry)
            change = remaining.pop(entry.filename, None)
            if change is not None:
                data = change(data) if callable(change) else change
            dst.writestr(entry.filename, data)
        for name, data in remaining.items():
            dst.writestr(name, data)
    return target


def save_docx(path: Path, *paragraphs: str) -> Path:
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    document.save(path)
    return path


def save_xlsx(path: Path, sheets: dict[str, list[list[Any]]]) -> Path:
    workbook = Workbook()
    workbook.remove(workbook.worksheets[0])
    for name, rows in sheets.items():
        sheet = workbook.create_sheet(name)
        for row in rows:
            sheet.append(row)
    workbook.save(path)
    return path


def make_legacy(source: Path, extension: str) -> Path:
    """Convert a file to a binary Office format and drop its extension, as uploads do."""
    subprocess.run(
        [
            str(libreoffice.find_soffice()),
            f"-env:UserInstallation={(source.parent / 'legacy-profile').as_uri()}",
            "--headless",
            "--convert-to",
            extension,
            "--outdir",
            str(source.parent),
            str(source),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
    upload = source.parent / f"upload-{extension}.bin"
    source.with_suffix(f".{extension}").rename(upload)
    assert upload.read_bytes().startswith(OLE_MAGIC)
    return upload


def fake_ole(*entry_names: str) -> bytes:
    """An OLE2 header followed by directory entries with the given names."""
    data = OLE_MAGIC.ljust(512, b"\x00")
    for name in entry_names:
        encoded = name.encode("utf-16-le") + b"\x00\x00"
        entry = encoded.ljust(64, b"\x00") + len(encoded).to_bytes(2, "little")
        data += entry.ljust(128, b"\x00")
    return data


# --------------------------------------------------------------------------------------
# Office to PDF
# --------------------------------------------------------------------------------------


def test_word_to_pdf_keeps_unicode_text_and_images(tmp_path: Path) -> None:
    document = Document()
    document.add_heading("Quarterly report", 1)
    document.add_paragraph("Ünïcödé Ελληνικά Русский")
    document.add_picture(io.BytesIO(red_png()))
    document.add_page_break()
    document.add_paragraph("Second page")
    source, output = tmp_path / "a.docx", tmp_path / "a.pdf"
    document.save(source)

    result = convert("word-to-pdf", source, output)

    text = pdf_text(output)
    for expected in ("Quarterly report", "Ünïcödé", "Ελληνικά", "Русский", "Second page"):
        assert expected in text
    assert result["pageCount"] == 2
    assert result["warnings"] == []
    assert count_pixels(output, is_red) > 500


def test_powerpoint_to_pdf_makes_one_page_per_slide(tmp_path: Path) -> None:
    presentation = Presentation()
    for title in ("First", "Second"):
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = title
    slide.shapes.add_picture(io.BytesIO(red_png()), Inches(1), Inches(3))
    source, output = tmp_path / "a.pptx", tmp_path / "a.pdf"
    presentation.save(source)

    result = convert("powerpoint-to-pdf", source, output)

    assert result["pageCount"] == 2
    assert "First" in pdf_text(output) and "Second" in pdf_text(output)
    assert count_pixels(output, is_red, page=1) > 500


def test_excel_to_pdf_calculates_formulas_and_draws_charts(tmp_path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.worksheets[0]
    for row in (["Name", "Value"], ["A", 1200], ["B", 34], ["Total", "=SUM(B2:B3)"]):
        sheet.append(row)
    chart = BarChart()
    chart.add_data(Reference(sheet, min_col=2, min_row=1, max_row=3), titles_from_data=True)
    chart.series[0].graphicalProperties.solidFill = "FF0000"
    sheet.add_chart(chart, "D2")
    source, output = tmp_path / "a.xlsx", tmp_path / "a.pdf"
    workbook.save(source)

    convert("excel-to-pdf", source, output)

    assert "1234" in pdf_text(output)
    assert count_pixels(output, is_red) > 200


def test_excel_to_pdf_selects_sheets(tmp_path: Path) -> None:
    source = save_xlsx(
        tmp_path / "a.xlsx", {"One": [["alpha"]], "Two": [["beta"]], "Three": [["gamma"]]}
    )
    output = tmp_path / "a.pdf"

    convert("excel-to-pdf", source, output, sheets=["Two", 3])
    text = pdf_text(output)
    assert "alpha" not in text and "beta" in text and "gamma" in text

    with fails("INVALID_PARAMETERS"):
        convert("excel-to-pdf", source, output, sheets=["Missing"])
    with fails("INVALID_PARAMETERS"):
        convert("excel-to-pdf", source, output, sheets="Two")


def test_excel_to_pdf_fits_columns_to_the_page(tmp_path: Path) -> None:
    source = save_xlsx(tmp_path / "a.xlsx", {"S": [[f"column {i}" for i in range(14)]]})
    fitted = convert("excel-to-pdf", source, tmp_path / "fit.pdf")
    natural = convert("excel-to-pdf", source, tmp_path / "nat.pdf", fitColumnsToPage=False)
    assert fitted["pageCount"] == 1
    assert natural["pageCount"] > 1

    wide = save_xlsx(tmp_path / "w.xlsx", {"S": [[f"column {i}" for i in range(90)]]})
    result = convert("excel-to-pdf", wide, tmp_path / "wide.pdf")
    assert any("too wide" in w for w in result["warnings"])


def test_excel_to_pdf_gridlines_option(tmp_path: Path) -> None:
    source = save_xlsx(tmp_path / "a.xlsx", {"S": [["x", "y"] for _ in range(20)]})

    def dark_pixels(**parameters: Any) -> int:
        convert("excel-to-pdf", source, tmp_path / "a.pdf", **parameters)
        return count_pixels(tmp_path / "a.pdf", lambda c: c[0] < 200)

    assert dark_pixels(showGridlines=True) > dark_pixels() + 500


def test_legacy_binary_formats(tmp_path: Path) -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    slide.shapes.title.text = "legacy slide"
    presentation.save(tmp_path / "p.pptx")
    cases = [
        ("word-to-pdf", save_docx(tmp_path / "w.docx", "legacy word"), "doc", "legacy word"),
        ("powerpoint-to-pdf", tmp_path / "p.pptx", "ppt", "legacy slide"),
        (
            "excel-to-pdf",
            save_xlsx(tmp_path / "e.xlsx", {"S": [["legacy cell"]]}),
            "xls",
            "legacy cell",
        ),
    ]
    for tool_id, source, extension, expected in cases:
        upload = make_legacy(source, extension)
        output = tmp_path / f"{extension}.pdf"
        convert(tool_id, upload, output)
        assert expected in pdf_text(output)

    with fails("INVALID_OFFICE_FILE"):
        convert("word-to-pdf", tmp_path / "upload-xls.bin", tmp_path / "x.pdf")


@pytest.mark.parametrize(
    "tool_id",
    [
        "word-to-pdf",
        "powerpoint-to-pdf",
        "excel-to-pdf",
        "pdf-to-word",
        "pdf-to-powerpoint",
        "pdf-to-excel",
    ],
)
def test_several_files_are_refused_instead_of_ignored(tool_id: str, tmp_path: Path) -> None:
    files = [save_docx(tmp_path / f"{i}.docx", "x") for i in range(2)]
    with fails("TOO_MANY_FILES"):
        run_tool(tool_id, files, tmp_path / "o")


def test_missing_libreoffice_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "SOFFICE_PATH", "/nonexistent/soffice")
    source = save_docx(tmp_path / "a.docx", "text")
    with fails("OFFICE_ENGINE_UNAVAILABLE"):
        convert("word-to-pdf", source, tmp_path / "a.pdf")
    assert not (tmp_path / "a.pdf").exists()


def test_page_limit_applies_to_the_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "MAX_PAGES_PER_JOB", 2)
    source = save_docx(tmp_path / "a.docx", *(["line"] * 200))
    with fails("TOO_MANY_PAGES"):
        convert("word-to-pdf", source, tmp_path / "a.pdf")
    assert not (tmp_path / "a.pdf").exists()


# --------------------------------------------------------------------------------------
# Office input security
# --------------------------------------------------------------------------------------


def test_macros_encryption_and_foreign_files_are_refused(tmp_path: Path) -> None:
    base = save_docx(tmp_path / "a.docx", "x")
    target = tmp_path / "upload.bin"

    rewrite_zip(base, target, {"word/vbaProject.bin": b"macro"})
    with fails("MACROS_NOT_ALLOWED"):
        inspect_office_file(target, WORD)

    def as_macro_type(data: bytes) -> bytes:
        return data.replace(
            b"openxmlformats-officedocument.wordprocessingml.document.main+xml",
            b"ms-word.document.macroEnabled.main+xml",
        )

    rewrite_zip(base, target, {"[Content_Types].xml": as_macro_type})
    with fails("MACROS_NOT_ALLOWED"):
        inspect_office_file(target, WORD)

    target.write_bytes(fake_ole("Workbook", "_VBA_PROJECT_CUR"))
    with fails("MACROS_NOT_ALLOWED"):
        inspect_office_file(target, EXCEL)

    target.write_bytes(fake_ole("EncryptedPackage", "EncryptionInfo"))
    with fails("PASSWORD_REQUIRED"):
        inspect_office_file(target, WORD)

    with fails("INVALID_OFFICE_FILE"):
        inspect_office_file(base, EXCEL)

    target.write_bytes(b"plain text")
    with fails("INVALID_OFFICE_FILE"):
        inspect_office_file(target, WORD)

    target.write_bytes(fake_ole("WordDocument"))
    assert inspect_office_file(target, WORD) is True
    assert inspect_office_file(base, WORD) is False


def test_zip_bomb_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(office_package, "MAX_UNCOMPRESSED_BYTES", 1024 * 1024)
    bomb = tmp_path / "bomb.docx"
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("word/document.xml", b"0" * (2 * 1024 * 1024))
    assert bomb.stat().st_size < 10_000
    with fails("FILE_TOO_LARGE"):
        inspect_office_file(bomb, WORD)


def add_relationship(rel_type: str, target: str, mode: str = "External") -> Any:
    relationship = (
        f'<Relationship Id="rIdX" Type="{rel_type}" Target="{target}" TargetMode="{mode}"/>'
    )
    return lambda data: data.replace(
        b"</Relationships>", relationship.encode() + b"</Relationships>"
    )


@pytest.mark.parametrize(
    ("kind", "target", "mode", "kept"),
    [
        ("image", "http://169.254.169.254/latest/meta-data", "External", False),
        ("image", "file:///etc/passwd", "External", False),
        ("image", "file:///etc/passwd", "Internal", False),
        ("attachedTemplate", "\\\\host\\share\\t.dotm", "External", False),
        ("externalLinkPath", "other.xlsx", "External", False),
        ("aFChunk", "chunk.html", "Internal", False),
        ("hyperlink", "https://example.com/", "External", True),
        ("image", "media/image1.png", "Internal", True),
    ],
)
def test_sanitizer_removes_references_outside_the_package(
    kind: str, target: str, mode: str, kept: bool, tmp_path: Path
) -> None:
    rel_type = IMAGE_REL.replace("/image", f"/{kind}")
    base = save_docx(tmp_path / "a.docx", "x")
    rels = "word/_rels/document.xml.rels"
    source = rewrite_zip(
        base, tmp_path / "b.docx", {rels: add_relationship(rel_type, target, mode)}
    )

    removed = sanitize_package(source, tmp_path / "c.docx")

    with zipfile.ZipFile(tmp_path / "c.docx") as package:
        assert (b"rIdX" in package.read(rels)) is kept
    assert removed == (0 if kept else 1)


def test_sanitizer_blanks_svg_images_with_external_content(tmp_path: Path) -> None:
    base = save_docx(tmp_path / "a.docx", "x")
    source = rewrite_zip(
        base,
        tmp_path / "b.docx",
        {
            "word/media/bad.svg": b'<svg><image href="file:///etc/passwd"/></svg>',
            "word/media/good.svg": b'<svg><use href="#shape"/></svg>',
        },
    )
    assert sanitize_package(source, tmp_path / "c.docx") == 1
    with zipfile.ZipFile(tmp_path / "c.docx") as package:
        assert b"passwd" not in package.read("word/media/bad.svg")
        assert b"#shape" in package.read("word/media/good.svg")


@pytest.fixture
def trap_server() -> Iterator[tuple[str, list[str]]]:
    """A local web server that records every request it receives."""
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(red_png())

        do_HEAD = do_OPTIONS = do_PROPFIND = do_GET

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}", requests
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("legacy", [False, True])
def test_documents_cannot_load_urls_or_local_files(
    legacy: bool,
    tmp_path: Path,
    trap_server: tuple[str, list[str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Holds even where the kernel does not allow the extra network namespace."""
    monkeypatch.setattr(libreoffice, "without_network", lambda: ())
    url, requests = trap_server
    secret_image = tmp_path / "secret.png"
    secret_image.write_bytes(red_png())
    secret_text = tmp_path / "secret.txt"
    secret_text.write_text("TOPSECRET")

    document = Document()
    document.add_paragraph("visible")
    document.add_picture(io.BytesIO(red_png()))
    document.add_picture(io.BytesIO(red_png()))
    document.save(tmp_path / "base.docx")
    rels = "word/_rels/document.xml.rels"

    def field(code: str) -> str:
        run = '<w:r><w:fldChar w:fldCharType="{}"/></w:r>'
        return (
            f"<w:p>{run.format('begin')}<w:r><w:instrText>{code}</w:instrText></w:r>"
            f"{run.format('separate')}<w:r><w:t>old</w:t></w:r>{run.format('end')}</w:p>"
        )

    def edit_body(data: bytes) -> bytes:
        text = data.decode()
        images = re.findall(r'r:embed="[^"]+"', text)
        # python-docx stores an identical image once, so both pictures share one id.
        text = text.replace(images[0], 'r:link="rIdA"', 1).replace(images[0], 'r:link="rIdB"', 1)
        fields = field(f'INCLUDEPICTURE "{url}/field"') + field(f'INCLUDETEXT "{secret_text}"')
        return text.replace("<w:sectPr", f"{fields}<w:sectPr", 1).encode()

    def edit_rels(data: bytes) -> bytes:
        for rel_id, target in (("rIdA", f"{url}/image"), ("rIdB", secret_image.as_uri())):
            data = add_relationship(IMAGE_REL, target)(data).replace(b"rIdX", rel_id.encode())
        return data

    source = rewrite_zip(
        tmp_path / "base.docx",
        tmp_path / "linked.docx",
        {"word/document.xml": edit_body, rels: edit_rels},
    )
    if legacy:
        source = make_legacy(source, "doc")
        requests.clear()

    result = convert("word-to-pdf", source, tmp_path / "out.pdf")

    text = pdf_text(tmp_path / "out.pdf")
    assert "visible" in text and "TOPSECRET" not in text
    assert count_pixels(tmp_path / "out.pdf", is_red) == 0
    assert requests == []
    if not legacy:
        assert any("were not loaded" in w for w in result["warnings"])


def test_workbook_formulas_cannot_load_urls_or_local_files(
    tmp_path: Path, trap_server: tuple[str, list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(libreoffice, "without_network", lambda: ())
    url, requests = trap_server
    secret = tmp_path / "secret.csv"
    secret.write_text("TOPSECRET\n")
    rows = [
        ["visible"],
        [f'=_xlfn.WEBSERVICE("{url}/formula")'],
        [f"='{secret.as_uri()}'#$secret.A1"],
    ]
    source = save_xlsx(tmp_path / "a.xlsx", {"S": rows})

    convert("excel-to-pdf", source, tmp_path / "out.pdf")

    text = pdf_text(tmp_path / "out.pdf")
    assert "visible" in text and "TOPSECRET" not in text
    assert requests == []


# --------------------------------------------------------------------------------------
# PDF to Office
# --------------------------------------------------------------------------------------

PROSE = [
    "This is a longer paragraph of ordinary text that",
    "wraps over several lines of the page, which have to",
    "be joined together again in the editable document.",
]


def test_pdf_to_word_rebuilds_paragraphs_headings_and_lists(tmp_path: Path) -> None:
    content = text_at(72, 720, "Main heading", 22, "F2")
    content += "".join(text_at(72, 680 - 14 * i, line) for i, line in enumerate(PROSE))
    content += "1 0 0 rg " + text_at(72, 610, "Red words") + "0 g "
    content += text_at(72, 580, "\x95") + text_at(90, 580, "First item")
    content += text_at(72, 564, "\x95") + text_at(90, 564, "Second item")
    source = make_pdf(tmp_path / "a.pdf", content)

    convert("pdf-to-word", source, tmp_path / "a.docx")

    paragraphs = Document(tmp_path / "a.docx").paragraphs
    by_text = {p.text: p for p in paragraphs}
    assert by_text["Main heading"].style.name.startswith("Heading")
    assert " ".join(PROSE) in by_text
    assert by_text["Red words"].runs[0].font.color.rgb == RGBColor(255, 0, 0)
    assert by_text["First item"].style.name == "List Bullet"
    assert by_text["Second item"].style.name == "List Bullet"


def test_pdf_to_word_reads_columns_one_after_the_other(tmp_path: Path) -> None:
    content = text_at(72, 740, "Title above both columns of the page", 18, "F2")
    for i in range(8):
        content += text_at(72, 700 - 14 * i, f"left side text number {i} runs on")
        content += text_at(330, 700 - 14 * i, f"right side text number {i} runs on")
    source = make_pdf(tmp_path / "a.pdf", content)

    convert("pdf-to-word", source, tmp_path / "a.docx")

    text = " ".join(p.text for p in Document(tmp_path / "a.docx").paragraphs)
    positions = [text.index(f"{side} side text number {i}") for side in ("left", "right")
                 for i in range(8)]
    assert positions == sorted(positions)


def ruled_table(rows: list[list[str]], top: float = 700) -> str:
    x_edges = [72.0, 200.0, 330.0, 460.0]
    y_edges = [top - 20 * i for i in range(len(rows) + 1)]
    content = grid(x_edges, y_edges)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            content += text_at(x_edges[c] + 4, y_edges[r + 1] + 6, value)
    return content


def test_pdf_to_word_keeps_tables(tmp_path: Path) -> None:
    rows = [["Name", "Qty", "Price"], ["Apple", "3", "1.50"], ["Pear", "", "2.25"]]
    source = make_pdf(tmp_path / "a.pdf", ruled_table(rows))
    convert("pdf-to-word", source, tmp_path / "a.docx")
    (table,) = Document(tmp_path / "a.docx").tables
    assert [[cell.text for cell in row.cells] for row in table.rows] == rows


def sheet_rows(path: Path, index: int = 0) -> list[tuple[Any, ...]]:
    return list(load_workbook(path).worksheets[index].iter_rows(values_only=True))


def test_pdf_to_excel_ruled_table_with_typed_values(tmp_path: Path) -> None:
    rows = [["Item", "Amount", "Share"], ["007", "$1,250.50", "12.5%"], ["B", "(30)", "=1+1"]]
    source = make_pdf(tmp_path / "a.pdf", ruled_table(rows))

    result = convert("pdf-to-excel", source, tmp_path / "a.xlsx")

    assert result["tableCount"] == 1
    assert sheet_rows(tmp_path / "a.xlsx") == [
        ("Item", "Amount", "Share"),
        ("007", 1250.5, 0.125),
        ("B", -30, "=1+1"),
    ]
    # Text from the PDF must never turn into a live formula.
    sheet = load_workbook(tmp_path / "a.xlsx").worksheets[0]
    assert sheet["C3"].data_type == "s"


def test_pdf_to_excel_table_without_lines(tmp_path: Path) -> None:
    content = ""
    for r, row in enumerate([("City", "People", "Area"), ("Oslo", "709", "454"),
                             ("Rome", "2748", "1285"), ("Bern", "134", "51")]):
        for x, value in zip((72, 220, 360), row, strict=True):
            content += text_at(x, 700 - 18 * r, value)
    source = make_pdf(tmp_path / "a.pdf", content)
    convert("pdf-to-excel", source, tmp_path / "a.xlsx")
    assert sheet_rows(tmp_path / "a.xlsx") == [
        ("City", "People", "Area"),
        ("Oslo", 709, 454),
        ("Rome", 2748, 1285),
        ("Bern", 134, 51),
    ]


def test_pdf_to_excel_joins_a_table_continued_on_the_next_page(tmp_path: Path) -> None:
    header = ["Id", "Name", "Value"]
    first = [header] + [[f"a{i}", "x", str(i)] for i in range(30)]
    second = [header] + [[f"b{i}", "y", str(i)] for i in range(5)]
    source = make_pdf(
        tmp_path / "a.pdf", ruled_table(first, top=720), ruled_table(second, top=720)
    )
    result = convert("pdf-to-excel", source, tmp_path / "a.xlsx")
    rows = sheet_rows(tmp_path / "a.xlsx")
    assert result["tableCount"] == 1
    assert [row[0] for row in rows] == ["Id", *(r[0] for r in first[1:] + second[1:])]


@pytest.mark.parametrize("name", ["scan.pdf", "tamil.pdf"])
def test_pdf_to_excel_without_a_table_fails(name: str, tmp_path: Path) -> None:
    with fails("NO_TABLES_FOUND"):
        convert("pdf-to-excel", real(name), tmp_path / "a.xlsx")
    assert not (tmp_path / "a.xlsx").exists()


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("1,234.56", 1234.56),
        ("-3%", -0.03),
        ("($50.25)", -50.25),
        ("0", 0),
        ("0.5", 0.5),
        ("007", None),
        ("2026-12-24", None),
        ("1,23", None),
        ("12345678901234567890", None),
        ("abc", None),
        ("", None),
    ],
)
def test_parse_number(text: str, value: float | None) -> None:
    parsed = parse_number(text)
    if value is None:
        assert parsed is None
    else:
        assert parsed is not None
        assert parsed[0] == pytest.approx(value)


@pytest.mark.parametrize("angle", [90, 180, 270])
def test_a_turned_page_is_read_upright(angle: int, tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "a.pdf", text_at(72, 700, "Turned page text"))
    with pikepdf.open(source) as pdf:
        pdf.pages[0].rotate(angle, relative=False)
        pdf.save(tmp_path / "turned.pdf")
    result = convert("pdf-to-word", tmp_path / "turned.pdf", tmp_path / "a.docx")
    assert Document(tmp_path / "a.docx").paragraphs[0].text == "Turned page text"
    assert not any("sideways" in w for w in result["warnings"])


def test_text_at_the_side_of_a_page_is_reported(tmp_path: Path) -> None:
    content = text_at(72, 700, "Normal") + text_at(72, 600, "text")
    content += "BT /F1 11 Tf 0 1 -1 0 40 300 Tm (Margin) Tj ET\n"
    source = make_pdf(tmp_path / "a.pdf", content)
    result = convert("pdf-to-word", source, tmp_path / "a.docx")
    assert any("sideways" in w for w in result["warnings"])


def test_fonts_without_known_characters_are_reported(tmp_path: Path) -> None:
    with pikepdf.open(real("tamil.pdf")) as pdf:
        for item in pdf.objects:
            if isinstance(item, pikepdf.Dictionary) and "/ToUnicode" in item:
                del item["/ToUnicode"]
        pdf.save(tmp_path / "a.pdf")
    for tool in ("pdf-to-word", "pdf-to-markdown"):
        with fails("NO_TEXT_FOUND"):
            convert(tool, tmp_path / "a.pdf", tmp_path / "a")


# --------------------------------------------------------------------------------------
# Real files
# --------------------------------------------------------------------------------------

READABLE = [
    "report.pdf", "embedded_font.pdf", "libreoffice.pdf", "inherited.pdf", "object_streams.pdf",
    "links.pdf", "damaged_xref.pdf", "tamil.pdf", "form.pdf", "attachment.pdf",
]
EXPORTS = ["pdf-to-word", "pdf-to-excel", "pdf-to-powerpoint", "pdf-to-markdown"]


def words(text: str) -> set[str]:
    return set(re.sub(r"[^\w\s\u0b80-\u0bff-]", " ", text).split())


def result_text(path: Path, kind: str) -> str:
    if kind == "md":
        return path.read_text(encoding="utf-8").replace("\\", "")
    if kind == "docx":
        document = Document(path)
        cells = [c.text for t in document.tables for row in t.rows for c in row.cells]
        return "\n".join([*(p.text for p in document.paragraphs), *cells])
    return "\n".join(s.notes_slide.notes_text_frame.text for s in Presentation(path).slides
                     if s.has_notes_slide)


@pytest.mark.parametrize("name", READABLE)
@pytest.mark.parametrize("kind", ["docx", "pptx", "md"])
def test_text_of_real_files_is_kept(name: str, kind: str, tmp_path: Path) -> None:
    tool = {"docx": "pdf-to-word", "pptx": "pdf-to-powerpoint", "md": "pdf-to-markdown"}[kind]
    output = tmp_path / "result.out"
    result = convert(tool, real(name), output)
    assert result["outputFormat"] == kind
    pages = pdfium.PdfDocument(real(name))
    expected = words("\n".join(p.get_textpage().get_text_bounded() for p in pages))
    assert len(pages) == result["pageCount"]
    assert expected and expected - words(result_text(output, kind)) == set()
    assert not any("images without text" in w for w in result["warnings"])


@pytest.mark.parametrize("tool", EXPORTS)
@pytest.mark.parametrize(("name", "code"), [
    ("encrypted_aes256.pdf", "PASSWORD_REQUIRED"), ("truncated.pdf", "INVALID_PDF"),
    ("freeze.pdf", "INVALID_PDF"),
])
def test_unusable_files_fail(tool: str, name: str, code: str, tmp_path: Path) -> None:
    with fails(code):
        convert(tool, real(name), tmp_path / "a")
    assert not (tmp_path / "a").exists()


@pytest.mark.parametrize("tool", ["pdf-to-word", "pdf-to-markdown"])
def test_a_scan_asks_for_ocr(tool: str, tmp_path: Path) -> None:
    with fails("NO_TEXT_FOUND"):
        convert(tool, real("scan.pdf"), tmp_path / "a")


def tamil_documents(folder: Path) -> dict[str, Path]:
    document = Document()
    document.add_heading("Heading", 1)
    document.add_paragraph(TAMIL)
    table = document.add_table(rows=2, cols=2, style="Table Grid")
    for cell, text in zip(table._cells, ["பெயர்", "Price", "மாம்பழம்", "120"], strict=True):
        cell.text = text
    document.add_picture(io.BytesIO(red_png()))
    document.save(folder / "word-to-pdf")
    slides = Presentation()
    slide = slides.slides.add_slide(slides.slide_layouts[5])
    slide.shapes.title.text = TAMIL
    slide.shapes.add_picture(io.BytesIO(red_png()), Inches(1), Inches(3))
    slides.save(folder / "powerpoint-to-pdf")
    workbook = Workbook()
    sheet = workbook.worksheets[0]
    sheet.title = "தமிழ்"
    sheet.append([TAMIL, 120])
    sheet.column_dimensions["A"].width = 40  # Excel cuts text off at a filled neighbour
    workbook.save(folder / "excel-to-pdf")
    return {t: folder / t for t in ("word-to-pdf", "powerpoint-to-pdf", "excel-to-pdf")}


@pytest.mark.parametrize("tool", ["word-to-pdf", "powerpoint-to-pdf", "excel-to-pdf"])
def test_tamil_office_documents(tool: str, tmp_path: Path) -> None:
    source = tamil_documents(tmp_path)[tool]
    output = tmp_path / "out.pdf"
    result = convert(tool, source, output)
    assert result["pageCount"] == 1
    if tool != "excel-to-pdf":
        assert count_pixels(output, is_red) > 500
    if tool == "word-to-pdf":
        assert "மாம்பழம்" in pdf_text(output) and "120" in pdf_text(output)
    assert_letters_are_kept(output)


def assert_letters_are_kept(pdf: Path) -> None:
    """Compare what the file says about its glyphs with the text that went in."""
    data = open_for_layout(pdf.read_bytes())
    text = "".join(c["text"] for page in data.pages for c in page.chars if not c["text"].isspace())
    data.close()
    assert "\ufffd" not in text
    assert re.sub(r"\s", "", TAMIL) in text


def test_word_there_and_back_opens_in_libreoffice(tmp_path: Path) -> None:
    pdf = tmp_path / "a.pdf"
    convert("word-to-pdf", tamil_documents(tmp_path)["word-to-pdf"], pdf)
    result = convert("pdf-to-word", pdf, tmp_path / "back.docx")
    assert result["tableCount"] == 1 and result["imageCount"] == 1
    document = Document(tmp_path / "back.docx")
    assert document.paragraphs[0].style.name.startswith("Heading")
    assert [c.text for c in document.tables[0]._cells] == ["பெயர்", "Price", "மாம்பழம்", "120"]
    assert any(TAMIL in p.text for p in document.paragraphs)
    convert("word-to-pdf", tmp_path / "back.docx", tmp_path / "again.pdf")
    assert_letters_are_kept(tmp_path / "again.pdf")
    assert count_pixels(tmp_path / "again.pdf", is_red) > 500


def test_filled_form_fields_are_kept(tmp_path: Path) -> None:
    form = tmp_path / "form.pdf"
    with pikepdf.open(real("form.pdf")) as pdf:
        names = [str(f.T) for f in pdf.Root.AcroForm.Fields if f.get("/FT") == "/Tx"]
    run_tool("pdf-forms", real("form.pdf"), form,
             fieldValues={names[0]: "Asha Raman", "agree": True})
    for tool, kind in (("pdf-to-word", "docx"), ("pdf-to-markdown", "md")):
        convert(tool, form, tmp_path / kind)
        text = result_text(tmp_path / kind, kind)
        assert "Asha Raman" in text and "India" in text


def test_tamil_text_keeps_its_size_in_word(tmp_path: Path) -> None:
    convert("pdf-to-word", real("tamil.pdf"), tmp_path / "a.docx")
    convert("word-to-pdf", tmp_path / "a.docx", tmp_path / "a.pdf")

    def heights(path: Path) -> int:
        rows = np.flatnonzero((render(path, 1, 2)[: 300] < 128).any(axis=(1, 2)))
        return int(np.split(rows, np.flatnonzero(np.diff(rows) > 8) + 1)[0].size)

    assert heights(tmp_path / "a.pdf") == pytest.approx(heights(real("tamil.pdf")), rel=0.25)


def test_excel_there_and_back(tmp_path: Path) -> None:
    rows = [["Item", "Qty", "Price"], ["மாம்பழம்", 3, 1.5], ["Pear", 12, 2.25]]
    source = save_xlsx(tmp_path / "a.xlsx", {"S": rows})
    convert("excel-to-pdf", source, tmp_path / "a.pdf", showGridlines=True)
    convert("pdf-to-excel", tmp_path / "a.pdf", tmp_path / "b.xlsx")
    assert sheet_rows(tmp_path / "b.xlsx") == [tuple(row) for row in rows]


def test_markdown_keeps_the_marks_of_bold_text(tmp_path: Path) -> None:
    source = make_pdf(
        tmp_path / "a.pdf",
        text_at(72, 700, "Plain text at the start of the page")
        + "BT /F2 11 Tf 72 660 Td (Bold one) Tj 1 0 0 rg ( and red) Tj ET\n",
    )
    convert("pdf-to-markdown", source, tmp_path / "a.md")
    lines = (tmp_path / "a.md").read_text("utf-8").split("\n")
    assert "**Bold one and red**" in lines


def test_a_title_above_a_table_is_a_heading(tmp_path: Path) -> None:
    source = make_pdf(
        tmp_path / "a.pdf",
        "BT /F2 18 Tf 72 740 Td (Price list) Tj ET\n"
        + grid([72, 172, 272], [700, 680, 660])
        + text_at(76, 686, "Name") + text_at(176, 686, "Qty")
        + text_at(76, 666, "Pear") + text_at(176, 666, "12"),
    )
    convert("pdf-to-markdown", source, tmp_path / "a.md")
    assert (tmp_path / "a.md").read_text("utf-8").startswith("# Price list\n")


def test_a_table_in_a_mostly_empty_grid_is_found(tmp_path: Path) -> None:
    source = make_pdf(
        tmp_path / "a.pdf",
        grid([72.0 + 40 * i for i in range(12)], [700.0 - 20 * i for i in range(15)])
        + text_at(76, 686, "Name") + text_at(116, 686, "Qty")
        + text_at(76, 666, "Pear") + text_at(116, 666, "12"),
    )
    convert("pdf-to-excel", source, tmp_path / "a.xlsx")
    rows = sheet_rows(tmp_path / "a.xlsx")
    assert rows[0][:2] == ("Name", "Qty") and rows[1][:2] == ("Pear", 12)


def test_a_chart_on_top_of_a_table_does_no_harm(tmp_path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.worksheets[0]
    for row in (["Name", "Value"], ["A", 1200], ["B", 34]):
        sheet.append(row)
    chart = BarChart()
    chart.add_data(Reference(sheet, min_col=2, min_row=1, max_row=3), titles_from_data=True)
    sheet.add_chart(chart, "D2")
    workbook.save(tmp_path / "a.xlsx")
    convert("excel-to-pdf", tmp_path / "a.xlsx", tmp_path / "a.pdf", showGridlines=True)
    convert("pdf-to-excel", tmp_path / "a.pdf", tmp_path / "b.xlsx")
    # The lines of the chart can divide rows, but no value is lost or moved to another column
    rows = [row[:2] for row in sheet_rows(tmp_path / "b.xlsx") if row[0] is not None]
    assert rows == [("Name", "Value"), ("A", 1200), ("B", 34)]
    convert("pdf-to-word", tmp_path / "a.pdf", tmp_path / "b.docx")
    convert("word-to-pdf", tmp_path / "b.docx", tmp_path / "c.pdf")


def test_pdf_to_markdown_headings_lists_and_tables(tmp_path: Path) -> None:
    document = Document()
    document.add_heading("Main title", 0)
    document.add_heading("First part", 1)
    document.add_paragraph("Plain text with a_name and 5 * 3.")
    for item in ("One", "Two"):
        document.add_paragraph(item, style="List Bullet")
    for item in ("Uno", "Dos"):
        document.add_paragraph(item, style="List Number")
    table = document.add_table(rows=2, cols=2, style="Table Grid")
    for cell, text in zip(table._cells, ["Name", "Qty", "a|b", "2"], strict=True):
        cell.text = text
    document.save(tmp_path / "a.docx")
    convert("word-to-pdf", tmp_path / "a.docx", tmp_path / "a.pdf")
    convert("pdf-to-markdown", tmp_path / "a.pdf", tmp_path / "a.md")
    text = (tmp_path / "a.md").read_text()
    assert re.search(r"^# Main title$", text, re.M)
    assert re.search(r"^##? First part$", text, re.M)
    assert "a\\_name and 5 \\* 3." in text
    assert "- One\n- Two" in text and "1. Uno\n2. Dos" in text
    assert "| Name | Qty |\n| --- | --- |\n| a\\|b | 2 |" in text


@pytest.mark.parametrize("name", [*READABLE, "scan.pdf"])
def test_pdf_to_powerpoint_looks_like_the_pdf(name: str, tmp_path: Path) -> None:
    result = convert("pdf-to-powerpoint", real(name), tmp_path / "a.pptx")
    slides = Presentation(tmp_path / "a.pptx")
    assert len(slides.slides) == result["pageCount"]
    for number, slide in enumerate(slides.slides, 1):
        (picture,) = slide.shapes
        image = Image.open(io.BytesIO(picture.image.blob)).convert("RGB")
        original = Image.fromarray(render(real(name), number, 1))
        small = np.asarray(image.resize(original.size, Image.Resampling.BOX)).astype(int)
        assert np.abs(small - np.asarray(original).astype(int)).mean() < 6
        assert picture.width / picture.height == pytest.approx(image.width / image.height, 0.01)
    assert any("slides are images" in w for w in result["warnings"])


def test_conversion_inside_the_limits_of_a_job(tmp_path: Path) -> None:
    source = tamil_documents(tmp_path)["word-to-pdf"].rename(tmp_path / "upload.bin")
    result = run_isolated(tool_in_job, "word-to-pdf", source, tmp_path / "result.out")
    assert result["pageCount"] == 1
    assert_valid_output(tmp_path / "result.out", 1)


def tool_in_job(tool: str, source: Path, output: Path) -> dict[str, Any]:
    return run(tool, source, output)


def test_stopping_a_job_stops_the_converter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid_file = tmp_path / "child.pid"
    engine = tmp_path / "slow-soffice"
    engine.write_text(f'#!/bin/sh\nsleep 60 &\necho $! > "{pid_file}"\nwait\n')
    engine.chmod(0o755)
    monkeypatch.setenv("SOFFICE_PATH", str(engine))
    source = save_docx(tmp_path / "a.docx", "x")
    with pytest.raises(Cancelled):
        run_isolated(
            tool_in_job, "word-to-pdf", source, tmp_path / "a.pdf",
            cancelled=lambda: pid_file.exists() and bool(pid_file.read_text().strip()),
        )
    status = Path(f"/proc/{pid_file.read_text().strip()}/stat")
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        # A killed process may stay behind as a zombie until init collects it
        if not status.exists() or status.read_text().rsplit(")", 1)[1].split()[0] == "Z":
            return
        time.sleep(0.05)
    pytest.fail("The converter is still running")
