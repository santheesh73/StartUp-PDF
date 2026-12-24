"""Tests for the Office converters: Word, PowerPoint and Excel to and from PDF."""

import asyncio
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

import pypdfium2 as pdfium
import pytest
from docx import Document
from docx.shared import RGBColor
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from app.core.config import settings
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.conversion import libreoffice, office_input
from app.engines.conversion.base import (
    ConversionResult,
    InputValidationError,
    SecurityViolationError,
)
from app.engines.conversion.manager import conversion_manager
from app.engines.conversion.office_input import (
    EXCEL,
    OLE_MAGIC,
    WORD,
    inspect_office_file,
    sanitize_package,
)
from app.engines.conversion.xlsx_pdf import parse_number
from app.main import app

needs_libreoffice = pytest.mark.skipif(
    not libreoffice.is_available(), reason="LibreOffice is not installed"
)

IMAGE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
RED = (255, 0, 0)


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


def convert(tool_id: str, source: Path, output: Path, **parameters: Any) -> ConversionResult:
    return asyncio.run(
        conversion_manager.execute_conversion(tool_id, [source], output, parameters)
    )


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


@needs_libreoffice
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
    assert result.page_count == 2
    assert result.metadata["engine"] == "libreoffice"
    assert result.warnings == []
    assert count_pixels(output, is_red) > 500


@needs_libreoffice
def test_powerpoint_to_pdf_makes_one_page_per_slide(tmp_path: Path) -> None:
    presentation = Presentation()
    for title in ("First", "Second"):
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = title
    slide.shapes.add_picture(io.BytesIO(red_png()), Inches(1), Inches(3))
    source, output = tmp_path / "a.pptx", tmp_path / "a.pdf"
    presentation.save(source)

    result = convert("powerpoint-to-pdf", source, output)

    assert result.page_count == 2
    assert "First" in pdf_text(output) and "Second" in pdf_text(output)
    assert count_pixels(output, is_red, page=1) > 500


@needs_libreoffice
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


@needs_libreoffice
def test_excel_to_pdf_selects_sheets(tmp_path: Path) -> None:
    source = save_xlsx(
        tmp_path / "a.xlsx", {"One": [["alpha"]], "Two": [["beta"]], "Three": [["gamma"]]}
    )
    output = tmp_path / "a.pdf"

    convert("excel-to-pdf", source, output, sheets=["Two", 3])
    text = pdf_text(output)
    assert "alpha" not in text and "beta" in text and "gamma" in text

    with pytest.raises(InputValidationError, match="requested sheet does not exist"):
        convert("excel-to-pdf", source, output, sheets=["Missing"])
    with pytest.raises(InputValidationError, match="must be a list"):
        convert("excel-to-pdf", source, output, sheets="Two")


@needs_libreoffice
def test_excel_to_pdf_fits_columns_to_the_page(tmp_path: Path) -> None:
    source = save_xlsx(tmp_path / "a.xlsx", {"S": [[f"column {i}" for i in range(14)]]})
    fitted = convert("excel-to-pdf", source, tmp_path / "fit.pdf")
    natural = convert("excel-to-pdf", source, tmp_path / "nat.pdf", fitColumnsToPage=False)
    assert fitted.page_count == 1
    assert natural.page_count > 1

    wide = save_xlsx(tmp_path / "w.xlsx", {"S": [[f"column {i}" for i in range(90)]]})
    result = convert("excel-to-pdf", wide, tmp_path / "wide.pdf")
    assert any(w.startswith("wide_sheet:") for w in result.warnings)


@needs_libreoffice
def test_excel_to_pdf_gridlines_option(tmp_path: Path) -> None:
    source = save_xlsx(tmp_path / "a.xlsx", {"S": [["x", "y"] for _ in range(20)]})

    def dark_pixels(**parameters: Any) -> int:
        convert("excel-to-pdf", source, tmp_path / "a.pdf", **parameters)
        return count_pixels(tmp_path / "a.pdf", lambda c: c[0] < 200)

    assert dark_pixels(showGridlines=True) > dark_pixels() + 500


@needs_libreoffice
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

    with pytest.raises(InputValidationError, match="not a Word document"):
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
    with pytest.raises(InputValidationError, match="exactly one file"):
        asyncio.run(conversion_manager.execute_conversion(tool_id, files, tmp_path / "o", {}))


def test_text_only_fallback_without_libreoffice_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "SOFFICE_PATH", "/nonexistent/soffice")
    source = save_docx(tmp_path / "a.docx", "Fallback text")
    result = convert("word-to-pdf", source, tmp_path / "a.pdf")
    assert any(w.startswith("reduced_fidelity:") for w in result.warnings)
    assert "Fallback text" in pdf_text(tmp_path / "a.pdf")


@needs_libreoffice
def test_page_limit_applies_to_the_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "MAX_PAGES_PER_JOB", 2)
    source = save_docx(tmp_path / "a.docx", *(["line"] * 200))
    with pytest.raises(InputValidationError, match="the limit is 2"):
        convert("word-to-pdf", source, tmp_path / "a.pdf")
    assert not (tmp_path / "a.pdf").exists()


# --------------------------------------------------------------------------------------
# Office input security
# --------------------------------------------------------------------------------------


def test_macros_encryption_and_foreign_files_are_refused(tmp_path: Path) -> None:
    base = save_docx(tmp_path / "a.docx", "x")
    target = tmp_path / "upload.bin"

    rewrite_zip(base, target, {"word/vbaProject.bin": b"macro"})
    with pytest.raises(SecurityViolationError, match="VBA macros detected"):
        inspect_office_file(target, WORD)

    def as_macro_type(data: bytes) -> bytes:
        return data.replace(
            b"openxmlformats-officedocument.wordprocessingml.document.main+xml",
            b"ms-word.document.macroEnabled.main+xml",
        )

    rewrite_zip(base, target, {"[Content_Types].xml": as_macro_type})
    with pytest.raises(SecurityViolationError, match="VBA macros detected"):
        inspect_office_file(target, WORD)

    target.write_bytes(fake_ole("Workbook", "_VBA_PROJECT_CUR"))
    with pytest.raises(SecurityViolationError, match="VBA macros detected"):
        inspect_office_file(target, EXCEL)

    target.write_bytes(fake_ole("EncryptedPackage", "EncryptionInfo"))
    with pytest.raises(InputValidationError, match="password-protected"):
        inspect_office_file(target, WORD)

    with pytest.raises(InputValidationError, match="not a valid Excel document"):
        inspect_office_file(base, EXCEL)

    target.write_bytes(b"plain text")
    with pytest.raises(InputValidationError, match="not a valid Word document"):
        inspect_office_file(target, WORD)

    target.write_bytes(fake_ole("WordDocument"))
    assert inspect_office_file(target, WORD) is True
    assert inspect_office_file(base, WORD) is False


def test_zip_bomb_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(office_input, "MAX_UNCOMPRESSED_BYTES", 1024 * 1024)
    bomb = tmp_path / "bomb.docx"
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("word/document.xml", b"0" * (2 * 1024 * 1024))
    assert bomb.stat().st_size < 10_000
    with pytest.raises(SecurityViolationError, match="expands beyond"):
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


@needs_libreoffice
@pytest.mark.parametrize("legacy", [False, True])
def test_documents_cannot_load_urls_or_local_files(
    legacy: bool,
    tmp_path: Path,
    trap_server: tuple[str, list[str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Holds even where the kernel does not allow the extra network namespace."""
    monkeypatch.setattr(libreoffice, "_network_isolation", lambda: ())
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
        assert any(w.startswith("external_content_removed:") for w in result.warnings)


@needs_libreoffice
def test_workbook_formulas_cannot_load_urls_or_local_files(
    tmp_path: Path, trap_server: tuple[str, list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(libreoffice, "_network_isolation", lambda: ())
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


def test_cancelling_a_conversion_kills_the_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The engine's children must die too: soffice is a launcher for the real process."""
    pid_file = tmp_path / "child.pid"
    engine = tmp_path / "slow-soffice"
    engine.write_text(f'#!/bin/sh\nsleep 60 &\necho $! > "{pid_file}"\nwait\n')
    engine.chmod(0o755)
    monkeypatch.setattr(settings, "SOFFICE_PATH", str(engine))
    monkeypatch.setattr(libreoffice, "_network_isolation", lambda: ())
    source = save_docx(tmp_path / "a.docx", "x")

    async def run() -> None:
        job = asyncio.create_task(
            conversion_manager.execute_conversion("word-to-pdf", [source], tmp_path / "a.pdf", {})
        )
        for _ in range(500):
            if pid_file.exists() and pid_file.read_text().strip():
                break
            await asyncio.sleep(0.01)
        job.cancel()
        with pytest.raises(asyncio.CancelledError):
            await job

    asyncio.run(run())

    status = Path(f"/proc/{pid_file.read_text().strip()}/stat")
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        # A killed process may stay behind as a zombie until init collects it.
        if not status.exists() or status.read_text().rsplit(")", 1)[1].split()[0] == "Z":
            return
        time.sleep(0.05)
    pytest.fail("the conversion engine is still running")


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

    assert result.metadata["tableCount"] == 1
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
    assert result.metadata["tableCount"] == 1
    assert [row[0] for row in rows] == ["Id", *(r[0] for r in first[1:] + second[1:])]


def test_pdf_to_excel_keeps_text_when_there_is_no_table(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "a.pdf", text_at(72, 700, "Just a sentence."))
    result = convert("pdf-to-excel", source, tmp_path / "a.xlsx")
    assert any(w.startswith("no_tables_detected:") for w in result.warnings)
    values = [value for row in sheet_rows(tmp_path / "a.xlsx") for value in row]
    assert "Just a sentence." in values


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


def test_pdf_to_powerpoint_places_editable_text(tmp_path: Path) -> None:
    source = make_pdf(
        tmp_path / "a.pdf",
        text_at(100, 400, "Slide title", 32) + "1 0 0 rg 500 100 200 100 re f",
        text_at(100, 400, "Second slide", 32),
        size=(960, 540),
    )
    result = convert("pdf-to-powerpoint", source, tmp_path / "a.pptx")

    presentation = Presentation(tmp_path / "a.pptx")
    assert result.page_count == len(presentation.slides) == 2
    assert presentation.slide_width / presentation.slide_height == pytest.approx(960 / 540, 0.01)
    texts = [
        [shape for shape in slide.shapes if shape.has_text_frame and shape.text_frame.text]
        for slide in presentation.slides
    ]
    assert [t[0].text_frame.text for t in texts] == ["Slide title", "Second slide"]
    assert texts[0][0].left / presentation.slide_width == pytest.approx(100 / 960, abs=0.01)


@pytest.mark.parametrize(
    ("tool_id", "extension"),
    [("pdf-to-word", "docx"), ("pdf-to-powerpoint", "pptx"), ("pdf-to-excel", "xlsx")],
)
def test_scanned_pdf_asks_for_ocr(tool_id: str, extension: str, tmp_path: Path) -> None:
    source = tmp_path / "scan.pdf"
    Image.new("RGB", (600, 800), "#dddddd").save(source)
    result = convert(tool_id, source, tmp_path / f"scan.{extension}")
    assert any(w.startswith("ocr_required:") for w in result.warnings)


def test_sideways_text_is_kept_as_an_image_and_reported(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "a.pdf", text_at(72, 700, "Turned page text"))
    document = pdfium.PdfDocument(source)
    document[0].set_rotation(90)
    document.save(tmp_path / "turned.pdf")
    document.close()
    result = convert("pdf-to-word", tmp_path / "turned.pdf", tmp_path / "a.docx")
    assert any(w.startswith("sideways_text:") for w in result.warnings)
    assert len(Document(tmp_path / "a.docx").inline_shapes) == 1


def test_damaged_pdf_is_reported(tmp_path: Path) -> None:
    source = tmp_path / "a.pdf"
    source.write_bytes(b"%PDF-1.4\n" + b"nothing useful\n" * 20 + b"startxref\n0\n%%EOF\n")
    with pytest.raises(InputValidationError, match="damaged"):
        convert("pdf-to-word", source, tmp_path / "a.docx")


def test_password_protected_pdf_is_reported(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "a.pdf", text_at(72, 700, "secret"))
    protected = tmp_path / "protected.pdf"
    asyncio.run(
        StandardPdfEngine().process_job(
            tool_id="protect-pdf",
            input_paths=[str(source)],
            output_path=str(protected),
            parameters={"password": "EnginePassword99"},
        )
    )
    with pytest.raises(InputValidationError, match="password-protected"):
        convert("pdf-to-word", protected, tmp_path / "a.docx")


# --------------------------------------------------------------------------------------
# Through the API
# --------------------------------------------------------------------------------------


@pytest.fixture
def live_client() -> Iterator[TestClient]:
    """A client whose event loop outlives single requests, so background jobs can finish."""
    with TestClient(app) as test_client:
        yield test_client


def run_job(client: TestClient, tool_id: str, filename: str, data: bytes) -> dict[str, Any]:
    upload = client.post("/api/v1/upload", files={"file": (filename, data)})
    assert upload.status_code in (200, 201), upload.text
    file_info = upload.json()
    created = client.post(
        "/api/v1/jobs",
        json={
            "toolId": tool_id,
            "parameters": {},
            "files": [
                {
                    "fileId": file_info["fileId"],
                    "filename": filename,
                    "sizeBytes": len(data),
                    "contentType": file_info.get("contentType"),
                }
            ],
        },
    )
    assert created.status_code == 202, created.text
    job: dict[str, Any] = created.json()
    deadline = time.monotonic() + 30
    while job["status"] in ("queued", "processing") and time.monotonic() < deadline:
        time.sleep(0.1)
        job = client.get(f"/api/v1/jobs/{job['jobId']}").json()
    assert job["status"] == "succeeded", job
    return job


def test_api_converts_a_pdf_to_word(live_client: TestClient, tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "a.pdf", text_at(72, 700, "Hello from the API"))
    job = run_job(live_client, "pdf-to-word", "a.pdf", source.read_bytes())
    download = live_client.get(job["result"]["downloadUrl"])
    assert download.status_code == 200
    assert Document(io.BytesIO(download.content)).paragraphs[0].text == "Hello from the API"


@needs_libreoffice
def test_api_accepts_a_legacy_word_document(live_client: TestClient, tmp_path: Path) -> None:
    upload = make_legacy(save_docx(tmp_path / "w.docx", "old format"), "doc")
    job = run_job(live_client, "word-to-pdf", "old.doc", upload.read_bytes())
    download = live_client.get(job["result"]["downloadUrl"])
    (tmp_path / "out.pdf").write_bytes(download.content)
    assert "old format" in pdf_text(tmp_path / "out.pdf")


def test_upload_refuses_a_renamed_file(client: TestClient) -> None:
    response = client.post("/api/v1/upload", files={"file": ("fake.doc", b"not a document")})
    assert response.status_code in (400, 415, 422)
