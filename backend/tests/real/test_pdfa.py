"""PDF to PDF/A. Every result is checked by veraPDF, the reference validator."""

import io
from pathlib import Path

import pikepdf
import pytest
from PIL import Image

from app.core.config import settings
from app.engines.optimization import PdfArchivalEngine, PdfAValidator
from app.engines.pdf.document import ToolError
from tests.fixtures.real import ENCRYPTED, marker, real
from tests.real.helpers import assert_valid_output, difference, render, run

LEVELS = ["PDF/A-1b", "PDF/A-2b", "PDF/A-3b"]
FILES = [
    "report.pdf", "embedded_font.pdf", "libreoffice.pdf", "inherited.pdf", "scan.pdf",
    "object_streams.pdf", "links.pdf", "tamil.pdf", "form.pdf", "attachment.pdf",
]


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("level", LEVELS)
def test_result_is_pdfa_and_looks_the_same(tmp_path: Path, name: str, level: str) -> None:
    out = tmp_path / "out.pdf"
    result = run("pdf-to-pdfa", real(name), out, conformanceLevel=level)
    assert result["validatedBy"] == "veraPDF"
    with pikepdf.open(out) as pdf:
        pages = len(pdf.pages)
        with pdf.open_metadata() as xmp:
            assert f"PDF/A-{xmp['pdfaid:part']}{xmp['pdfaid:conformance'].lower()}" == level
    assert_valid_output(out, pages)
    for number in range(1, pages + 1):
        assert difference(render(real(name), number), render(out, number)) < 0.01


def test_text_and_markers_stay(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("pdf-to-pdfa", real("report.pdf"), out)
    assert_valid_output(out, 3, {n: [marker(n)] for n in (1, 2, 3)})


def test_attachments_stay_only_in_pdfa_3(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    source = real("attachment.pdf")
    with pikepdf.open(source) as pdf:
        before = {name: item.get_file().read_bytes() for name, item in pdf.attachments.items()}
    assert before
    run("pdf-to-pdfa", source, out, conformanceLevel="PDF/A-3b")
    with pikepdf.open(out) as pdf:
        after = {name: item.get_file().read_bytes() for name, item in pdf.attachments.items()}
    assert after == before
    result = run("pdf-to-pdfa", source, out, conformanceLevel="PDF/A-2b")
    assert any("attached files" in w for w in result["warnings"])
    with pikepdf.open(out) as pdf:
        assert not len(pdf.attachments)


def fails(source: Path, out: Path, **parameters: object) -> str:
    with pytest.raises(ToolError) as caught:
        run("pdf-to-pdfa", source, out, **parameters)
    assert not out.exists()
    return caught.value.code


@pytest.mark.parametrize("name", sorted(ENCRYPTED))
def test_protected_files_are_refused(tmp_path: Path, name: str) -> None:
    assert fails(real(name), tmp_path / "out.pdf") == "PASSWORD_REQUIRED"


def test_unknown_font_fails(tmp_path: Path) -> None:
    source = tmp_path / "in.pdf"
    with pikepdf.open(real("report.pdf")) as pdf:
        for item in pdf.objects:
            if isinstance(item, pikepdf.Dictionary) and item.get("/Type") == pikepdf.Name.Font:
                item.BaseFont = pikepdf.Name("/SomeCompanyFont")
        pdf.save(source)
    assert fails(source, tmp_path / "out.pdf") == "FONT_NOT_EMBEDDED"


def test_transparency_fails_only_in_pdfa_1(tmp_path: Path) -> None:
    source, picture = tmp_path / "in.pdf", tmp_path / "half.png"
    Image.new("RGBA", (20, 20), (255, 0, 0, 128)).save(picture)
    region = {
        "type": "image", "pageNumber": 1, "imageBytes": picture.read_bytes(),
        "x": 50, "y": 50, "width": 100, "height": 100, "opacity": 0.5,
    }
    run("edit-pdf", real("report.pdf"), source, operations=[region])
    out = tmp_path / "out.pdf"
    assert fails(source, out, conformanceLevel="PDF/A-1b") == "PDFA_NOT_POSSIBLE"
    run("pdf-to-pdfa", source, out, conformanceLevel="PDF/A-2b")


def test_wrong_level_is_refused(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    assert fails(real("report.pdf"), out, conformanceLevel="PDF/A-9z") == "INVALID_PARAMETERS"


def test_nothing_is_claimed_without_the_validator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "VERAPDF_PATH", str(tmp_path / "missing"))
    assert fails(real("report.pdf"), tmp_path / "out.pdf") == "PDFA_VALIDATOR_UNAVAILABLE"
    report = PdfAValidator.validate(real("report.pdf").read_bytes())
    assert (report.status, report.isCompliant) == ("UNAVAILABLE", False)


def test_validator_reports_ordinary_files_as_failed() -> None:
    content = real("report.pdf").read_bytes()
    report = PdfAValidator.validate(content)
    assert (report.status, report.isCompliant) == ("FAILED", False)
    assert report.checks and not any(check.passed for check in report.checks)
    converted, verdict, _ = PdfArchivalEngine.convert_to_pdfa(content)
    assert verdict.isCompliant and PdfAValidator.validate(converted).isCompliant
    with pikepdf.open(io.BytesIO(converted)) as pdf:
        assert len(pdf.pages) == 3


def test_pdfa_result_without_pdf_extension(tmp_path: Path) -> None:
    """The worker writes results to files that end in .out, which veraPDF skips by default."""
    out = tmp_path / "job.out"
    assert run("pdf-to-pdfa", real("report.pdf"), out)["isCompliant"] is True
