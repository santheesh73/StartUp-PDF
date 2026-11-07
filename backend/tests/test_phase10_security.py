"""Phase 10 Security Hardening Comprehensive Test Suite.

Covers:
- PDF Repair (XRef rebuilding, catalog reconstruction, stream recovery)
- PDF Encryption (ISO 32000-1 §7.6 standard security handler)
- PDF Decryption (authorized password unlocking, /Encrypt removal)
- PDF Redaction (deep structural content stream purge, metadata sanitization, blackout rectangle)
- OCR PDF (inspection, searchable invisible text layer embedding)
- StandardPdfEngine dispatches for all 5 security tools
"""

import tempfile
from pathlib import Path

import pytest

from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.security.crypto import PdfSecurityEngine, SecurityError
from app.engines.security.ocr import OcrEngineAdapter
from app.engines.security.redaction import PdfRedactionEngine, RedactionError
from app.engines.security.repair import PdfRepairEngine
from tests.fixtures.sample_pdfs import SamplePdfFixtures

# ==============================================================================
# 1. PDF Repair Tests
# ==============================================================================


def test_repair_corrupted_xref() -> None:
    """Repair PDF with intentionally corrupted XRef offsets."""
    valid_pdf = SamplePdfFixtures.create_single_page_pdf()
    # Corrupt xref by replacing xref table numbers with garbage
    xref_idx = valid_pdf.rfind(b"xref")
    assert xref_idx != -1
    corrupted_pdf = (
        valid_pdf[: xref_idx + 5]
        + b"garbage_corrupted_xref_entries\n"
        + valid_pdf[xref_idx + 50 :]
    )

    result = PdfRepairEngine.repair(corrupted_pdf)
    assert result.status in ("repaired_and_validated", "recovered_with_warnings")
    assert result.page_count >= 1
    assert result.salvaged_objects_count >= 1
    assert result.output_bytes.startswith(b"%PDF-")
    assert b"trailer" in result.output_bytes
    assert b"%%EOF" in result.output_bytes


def test_repair_missing_pages_root() -> None:
    """Repair PDF where /Pages tree root dictionary was removed."""
    valid_pdf = SamplePdfFixtures.create_multi_page_pdf(2)
    # Remove /Type /Pages object
    corrupted = valid_pdf.replace(b"/Type /Pages", b"/Type /BrokenPages")

    result = PdfRepairEngine.repair(corrupted)
    assert result.status in ("repaired_and_validated", "recovered_with_warnings")
    assert result.page_count == 2
    assert b"/Type /Pages" in result.output_bytes


def test_repair_leading_junk_bytes() -> None:
    """Repair PDF with leading garbage prepended before %PDF- header."""
    valid_pdf = SamplePdfFixtures.create_single_page_pdf()
    junk = b"\x00\xff\xfeTRASH_LEADING_BYTES\r\n"
    corrupted = junk + valid_pdf

    result = PdfRepairEngine.repair(corrupted)
    assert result.status in ("repaired_and_validated", "recovered_with_warnings")
    assert result.page_count == 1
    assert any("Stripped" in w for w in result.warnings)
    assert result.output_bytes.startswith(b"%PDF-")


def test_repair_unrecoverable_non_pdf() -> None:
    """Irreparable random binary returns status='not_recoverable'."""
    random_bytes = b"This is just a plain text file, not a PDF document at all."
    result = PdfRepairEngine.repair(random_bytes)
    assert result.status == "not_recoverable"
    assert result.page_count == 0
    assert result.output_bytes == b""
    assert len(result.warnings) > 0


# ==============================================================================
# 2. PDF Encryption & Decryption (Protect & Unlock) Tests
# ==============================================================================


def test_encrypt_pdf_with_user_password() -> None:
    """Encrypt PDF and verify standard ISO 32000-1 security dictionary entries."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    enc_res = PdfSecurityEngine.encrypt_pdf(pdf_bytes, user_password="SecretPassword123")

    assert enc_res.key_length == 128
    assert enc_res.user_password_required is True
    assert b"/Encrypt" in enc_res.encrypted_bytes
    assert b"/Filter /Standard" in enc_res.encrypted_bytes
    assert b"/V 2" in enc_res.encrypted_bytes
    assert b"/R 3" in enc_res.encrypted_bytes
    assert b"/Length 128" in enc_res.encrypted_bytes
    assert b"/O <" in enc_res.encrypted_bytes
    assert b"/U <" in enc_res.encrypted_bytes


def test_encrypt_pdf_with_user_and_owner_passwords() -> None:
    """Encrypt with distinct user and owner passwords."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    enc_res = PdfSecurityEngine.encrypt_pdf(
        pdf_bytes,
        user_password="UserPass",
        owner_password="OwnerMasterPass",
    )
    assert enc_res.encrypted_bytes.startswith(b"%PDF-")
    assert b"/Encrypt" in enc_res.encrypted_bytes


def test_encrypt_already_encrypted_raises_security_error() -> None:
    """Re-encrypting an encrypted PDF without unlocking first raises SecurityError."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    enc_res = PdfSecurityEngine.encrypt_pdf(pdf_bytes, user_password="pass")

    with pytest.raises(SecurityError, match="already encrypted"):
        PdfSecurityEngine.encrypt_pdf(enc_res.encrypted_bytes, user_password="pass2")


def test_unlock_encrypted_pdf_with_valid_password() -> None:
    """Decrypt PDF with the correct user password and verify /Encrypt is stripped."""
    pdf_bytes = SamplePdfFixtures.create_multi_page_pdf(2)
    pwd = "CorrectHorseBatteryStaple"
    enc_res = PdfSecurityEngine.encrypt_pdf(pdf_bytes, user_password=pwd)

    dec_res = PdfSecurityEngine.unlock_pdf(enc_res.encrypted_bytes, password=pwd)
    assert dec_res.was_encrypted is True
    assert dec_res.page_count == 2
    assert b"/Encrypt" not in dec_res.decrypted_bytes
    assert dec_res.decrypted_bytes.startswith(b"%PDF-")


def test_unlock_encrypted_pdf_with_owner_password() -> None:
    """Owner password successfully unlocks the document."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    enc_res = PdfSecurityEngine.encrypt_pdf(
        pdf_bytes,
        user_password="user",
        owner_password="ownerMaster",
    )

    dec_res = PdfSecurityEngine.unlock_pdf(enc_res.encrypted_bytes, password="ownerMaster")
    assert dec_res.was_encrypted is True
    assert b"/Encrypt" not in dec_res.decrypted_bytes


def test_unlock_with_invalid_password_raises_security_error() -> None:
    """Invalid password must be rejected with SecurityError."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    enc_res = PdfSecurityEngine.encrypt_pdf(pdf_bytes, user_password="CorrectPassword")

    with pytest.raises(SecurityError, match="Invalid password"):
        PdfSecurityEngine.unlock_pdf(enc_res.encrypted_bytes, password="WrongPassword")


def test_unlock_unencrypted_pdf_returns_intact() -> None:
    """Unlocking an unencrypted PDF returns the intact original."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    dec_res = PdfSecurityEngine.unlock_pdf(pdf_bytes, password="any")
    assert dec_res.was_encrypted is False
    assert dec_res.decrypted_bytes == pdf_bytes


# ==============================================================================
# 3. PDF Redaction Tests
# ==============================================================================


def test_redact_target_text_purges_glyphs() -> None:
    """Target text is structurally purged from content stream bytes."""
    # Create single-page PDF containing known sample text
    pdf_bytes = SamplePdfFixtures.create_text_pdf("Hello, Startup-PDF!")
    assert b"Hello, Startup-PDF!" in pdf_bytes

    result = PdfRedactionEngine.redact(
        pdf_bytes,
        target_text="Startup-PDF",
        sanitize_metadata=True,
    )
    assert result.page_count == 1
    assert result.redactions_applied >= 1
    assert "Startup-PDF" in result.purged_terms
    # Invariant: the target string must NOT exist in the output bytes
    assert b"Startup-PDF" not in result.output_bytes
    assert result.output_bytes.startswith(b"%PDF-")


def test_redact_metadata_sanitization() -> None:
    """Target terms in document /Info dictionary are sanitized to [REDACTED]."""
    # Create PDF with metadata title
    pdf_bytes = (
        b"%PDF-1.7\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Count 1 /Kids [ 3 0 R ] >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] >>\nendobj\n"
        b"4 0 obj\n<< /Title (Top Secret Document) /Author (Agent Smith) >>\nendobj\n"
        b"xref\n0 5\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000121 00000 n \n"
        b"0000000206 00000 n \n"
        b"trailer\n<< /Size 5 /Root 1 0 R /Info 4 0 R >>\n"
        b"startxref\n280\n%%EOF\n"
    )

    result = PdfRedactionEngine.redact(
        pdf_bytes,
        target_text="Top Secret",
        sanitize_metadata=True,
    )
    assert b"Top Secret" not in result.output_bytes
    assert b"[REDACTED]" in result.output_bytes


def test_redact_coordinate_blackout_rectangle() -> None:
    """Region-based redaction appends blackout rectangle operator."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    regions = [{"x": 100, "y": 200, "width": 150, "height": 30}]

    result = PdfRedactionEngine.redact(pdf_bytes, regions=regions)
    assert result.redactions_applied >= 1
    # Check for blackout fill operator 're f' in stream
    assert b"re f" in result.output_bytes
    assert b"0 0 0 rg" in result.output_bytes


def test_redact_missing_parameters_raises_error() -> None:
    """Calling redact without text or regions raises RedactionError."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    with pytest.raises(RedactionError, match="Either 'targetText' or 'regions'"):
        PdfRedactionEngine.redact(pdf_bytes)


# ==============================================================================
# 4. OCR PDF & Text Layer Tests
# ==============================================================================


def test_ocr_inspect_document_classifies_pages() -> None:
    """Document inspector accurately distinguishes text pages from image-only pages."""
    text_pdf = SamplePdfFixtures.create_text_pdf("Invoice number 12345")
    inspection_text = OcrEngineAdapter.inspect_document(text_pdf)
    assert inspection_text.page_count == 1
    assert inspection_text.has_extractable_text is True
    assert 1 in inspection_text.text_pages
    assert inspection_text.needs_ocr is False

    # Image-only / blank page without text contents
    raster_pdf = SamplePdfFixtures.create_single_page_pdf()
    inspection_raster = OcrEngineAdapter.inspect_document(raster_pdf)
    assert inspection_raster.has_extractable_text is False
    assert 1 in inspection_raster.image_only_pages
    assert inspection_raster.needs_ocr is True


def test_ocr_embed_searchable_invisible_text_layer() -> None:
    """Embed invisible text overlay (3 Tr render mode) onto document page."""
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    recognized = {1: "Recognized Invoice Total: $1,250.00"}

    searchable_pdf = OcrEngineAdapter.embed_searchable_text_layer(
        pdf_bytes,
        recognized_texts=recognized,
    )

    assert searchable_pdf.startswith(b"%PDF-")
    # Verify 3 Tr (render mode: invisible text) operator
    assert b"3 Tr" in searchable_pdf
    # Verify recognized text content is embedded
    assert b"Recognized Invoice Total: $1,250.00" in searchable_pdf
    # Verify font reference
    assert b"/F_OCR" in searchable_pdf


# ==============================================================================
# 5. StandardPdfEngine Integration Tests (process_job dispatches)
# ==============================================================================


@pytest.mark.asyncio
async def test_standard_engine_repair_pdf() -> None:
    """StandardPdfEngine dispatches repair-pdf end-to-end."""
    engine = StandardPdfEngine()
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    # Prepend junk to simulate corrupted header
    corrupted = b"corrupted_junk_header\n" + pdf_bytes

    with tempfile.TemporaryDirectory() as temp_dir:
        in_path = Path(temp_dir) / "corrupt.pdf"
        out_path = Path(temp_dir) / "repaired.pdf"
        in_path.write_bytes(corrupted)

        res = await engine.process_job(
            tool_id="repair-pdf",
            input_paths=[str(in_path)],
            output_path=str(out_path),
            parameters={},
        )

        assert res["toolId"] == "repair-pdf"
        assert res["pageCount"] == 1
        assert out_path.is_file()
        assert out_path.stat().st_size > 0


@pytest.mark.asyncio
async def test_standard_engine_protect_and_unlock_pdf() -> None:
    """StandardPdfEngine dispatches protect-pdf then unlock-pdf roundtrip."""
    engine = StandardPdfEngine()
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()

    with tempfile.TemporaryDirectory() as temp_dir:
        orig_path = Path(temp_dir) / "orig.pdf"
        enc_path = Path(temp_dir) / "enc.pdf"
        dec_path = Path(temp_dir) / "dec.pdf"
        orig_path.write_bytes(pdf_bytes)

        # 1. Protect
        prot_res = await engine.process_job(
            tool_id="protect-pdf",
            input_paths=[str(orig_path)],
            output_path=str(enc_path),
            parameters={"password": "EnginePassword99"},
        )
        assert prot_res["toolId"] == "protect-pdf"
        assert prot_res["encrypted"] is True
        assert b"/Encrypt" in enc_path.read_bytes()

        # 2. Unlock
        unl_res = await engine.process_job(
            tool_id="unlock-pdf",
            input_paths=[str(enc_path)],
            output_path=str(dec_path),
            parameters={"password": "EnginePassword99"},
        )
        assert unl_res["toolId"] == "unlock-pdf"
        assert unl_res["unlocked"] is True
        assert b"/Encrypt" not in dec_path.read_bytes()


@pytest.mark.asyncio
async def test_standard_engine_redact_pdf() -> None:
    """StandardPdfEngine dispatches redact-pdf end-to-end."""
    engine = StandardPdfEngine()
    pdf_bytes = SamplePdfFixtures.create_text_pdf("Confidential Startup-PDF Data")

    with tempfile.TemporaryDirectory() as temp_dir:
        in_path = Path(temp_dir) / "input.pdf"
        out_path = Path(temp_dir) / "redacted.pdf"
        in_path.write_bytes(pdf_bytes)

        res = await engine.process_job(
            tool_id="redact-pdf",
            input_paths=[str(in_path)],
            output_path=str(out_path),
            parameters={"targetText": "Startup-PDF"},
        )

        assert res["toolId"] == "redact-pdf"
        assert res["redactionsApplied"] >= 1
        assert b"Startup-PDF" not in out_path.read_bytes()


@pytest.mark.asyncio
async def test_standard_engine_ocr_pdf() -> None:
    """StandardPdfEngine dispatches ocr-pdf with honest fallback or text embedding."""
    engine = StandardPdfEngine()
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()

    with tempfile.TemporaryDirectory() as temp_dir:
        in_path = Path(temp_dir) / "scan.pdf"
        out_path = Path(temp_dir) / "ocr.pdf"
        in_path.write_bytes(pdf_bytes)

        res = await engine.process_job(
            tool_id="ocr-pdf",
            input_paths=[str(in_path)],
            output_path=str(out_path),
            parameters={"language": "eng", "recognizedTexts": {1: "Extracted Invoice Content"}},
        )

        assert res["toolId"] == "ocr-pdf"
        assert res["language"] == "eng"
        assert b"Extracted Invoice Content" in out_path.read_bytes()
