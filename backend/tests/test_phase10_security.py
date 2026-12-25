"""Repair, Protect, Unlock, Redact and OCR through the engine.

The earlier version of this file looked for certain bytes in the output, such as an RC4
encryption dictionary or a black rectangle drawn over text that was still there. These tests
read the results with independent programs instead. More tests are in tests/real.
"""

from pathlib import Path

import pikepdf
import pytest

from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.pdf.document import ToolError
from tests.fixtures.reading import text_of
from tests.fixtures.sample_pdfs import SamplePdfFixtures
from tests.real.helpers import assert_valid_output, dark, leaks, render, run_tool


@pytest.fixture
def out(tmp_path: Path) -> Path:
    return tmp_path / "output.pdf"


def save(folder: Path, content: bytes, name: str = "input.pdf") -> Path:
    path = folder / name
    path.write_bytes(content)
    return path


def protect(folder: Path, content: bytes, **parameters: object) -> Path:
    path = folder / "protected.pdf"
    run_tool("protect-pdf", save(folder, content), path, **parameters)
    return path


def error_of(tool: str, source: Path, out: Path, **parameters: object) -> str:
    with pytest.raises(ToolError) as caught:
        run_tool(tool, source, out, **parameters)
    assert not out.exists()
    return caught.value.code


# Repair


def test_repair_corrupted_xref(tmp_path: Path, out: Path) -> None:
    valid = SamplePdfFixtures.create_single_page_pdf()
    start = valid.rfind(b"xref", 0, valid.rfind(b"startxref"))
    broken = valid[: start + 5] + b"garbage_corrupted_xref_entries\n" + valid[start + 50 :]
    run_tool("repair-pdf", save(tmp_path, broken), out)
    assert_valid_output(out, 1)


def test_repair_leading_junk_bytes(tmp_path: Path, out: Path) -> None:
    junk = b"\x00\xff\xfeTRASH_LEADING_BYTES\r\n"
    source = save(tmp_path, junk + SamplePdfFixtures.create_single_page_pdf())
    run_tool("repair-pdf", source, out)
    assert_valid_output(out, 1)
    assert out.read_bytes().startswith(b"%PDF-")


def test_repair_wrong_page_tree_type(tmp_path: Path, out: Path) -> None:
    valid = SamplePdfFixtures.create_multi_page_pdf(2)
    source = save(tmp_path, valid.replace(b"/Type /Pages", b"/Type /Pagez"))
    run_tool("repair-pdf", source, out)
    assert_valid_output(out, 2)


def test_repair_unrecoverable_non_pdf(tmp_path: Path, out: Path) -> None:
    source = save(tmp_path, b"This is just a plain text file, not a PDF document at all.")
    assert error_of("repair-pdf", source, out) == "REPAIR_FAILED"


# Protect and Unlock


def test_protect_uses_aes_256(tmp_path: Path) -> None:
    path = protect(
        tmp_path, SamplePdfFixtures.create_single_page_pdf(), password="SecretPassword123"
    )
    with pytest.raises(pikepdf.PasswordError):
        pikepdf.open(path)
    with pikepdf.open(path, password="SecretPassword123") as pdf:
        assert (pdf.encryption.R, pdf.encryption.bits) == (6, 256)


def test_protect_twice_is_refused(tmp_path: Path, out: Path) -> None:
    path = protect(tmp_path, SamplePdfFixtures.create_single_page_pdf(), password="pass-1234")
    assert error_of("protect-pdf", path, out, password="pass-5678") == "PASSWORD_REQUIRED"


@pytest.mark.parametrize("password", ["user-password", "owner-password"])
def test_unlock_with_either_password(tmp_path: Path, out: Path, password: str) -> None:
    path = protect(
        tmp_path, SamplePdfFixtures.create_multi_page_pdf(2),
        password="user-password", ownerPassword="owner-password",
    )
    result = run_tool("unlock-pdf", path, out, password=password)
    assert result["unlocked"] is True
    assert_valid_output(out, 2)
    with pikepdf.open(out) as pdf:
        assert not pdf.is_encrypted


def test_unlock_with_wrong_password(tmp_path: Path, out: Path) -> None:
    path = protect(tmp_path, SamplePdfFixtures.create_single_page_pdf(), password="correct-one")
    assert error_of("unlock-pdf", path, out, password="WrongPassword") == "WRONG_PASSWORD"


def test_unlock_unprotected_file_says_so(tmp_path: Path, out: Path) -> None:
    """Returning the input unchanged is not a success."""
    source = save(tmp_path, SamplePdfFixtures.create_single_page_pdf())
    assert error_of("unlock-pdf", source, out, password="any") == "NOT_ENCRYPTED"


# Redact


def test_redact_removes_the_text(tmp_path: Path, out: Path) -> None:
    source = save(tmp_path, SamplePdfFixtures.create_text_pdf("Hello, Startup-PDF!"))
    assert "Startup-PDF" in text_of(source.read_bytes())
    result = run_tool("redact-pdf", source, out, targetText="Startup-PDF")
    assert result["redactionsApplied"] >= 1
    assert_valid_output(out, 1)
    assert not leaks(out, "Startup-PDF!")


def test_redact_without_a_match_fails(tmp_path: Path, out: Path) -> None:
    source = save(tmp_path, SamplePdfFixtures.create_text_pdf("Hello"))
    assert error_of("redact-pdf", source, out, targetText="absent") == "NO_MATCHES_FOUND"


def test_redact_region_becomes_black(tmp_path: Path, out: Path) -> None:
    source = save(tmp_path, SamplePdfFixtures.create_single_page_pdf())
    region = {"pageNumber": 1, "x": 100, "y": 200, "width": 150, "height": 30}
    run_tool("redact-pdf", source, out, regions=[region])
    box = (102 / 612, 202 / 792, 248 / 612, 228 / 792)
    assert dark(render(out), box) > 0.99


def test_redact_needs_text_or_regions(tmp_path: Path, out: Path) -> None:
    source = save(tmp_path, SamplePdfFixtures.create_single_page_pdf())
    assert error_of("redact-pdf", source, out) == "INVALID_PARAMETERS"


# OCR


def test_ocr_ignores_text_sent_by_the_client(tmp_path: Path, out: Path) -> None:
    source = save(tmp_path, SamplePdfFixtures.create_single_page_pdf())
    parameters = {"language": "eng", "recognizedTexts": {"1": "Invented invoice"}}
    try:
        run_tool("ocr-pdf", source, out, **parameters)
    except ToolError:
        return  # An empty page has no words to find
    assert "Invented" not in text_of(out.read_bytes())


@pytest.mark.parametrize(
    "tool", ["repair-pdf", "protect-pdf", "unlock-pdf", "redact-pdf", "ocr-pdf"]
)
def test_engine_offers_the_tool(tool: str) -> None:
    assert StandardPdfEngine().supports_tool(tool)
