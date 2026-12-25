"""Comprehensive Phase 13 tests for PDF Optimization, Accessibility & Archiving."""

import io
from pathlib import Path

import pikepdf
import pytest
from fastapi.testclient import TestClient

from app.engines.optimization import (
    PdfAccessibilityEngine,
    PdfArchivalEngine,
    PdfAValidator,
    PdfCompressionEngine,
    PdfOptimizationAnalysisEngine,
)
from app.engines.security.signatures import DigitalSignatureOptions, PdfSignatureEngine
from app.schemas.optimization import (
    AccessibilityFindingSeverity,
    CompressionParameters,
    CompressionProfile,
    PdfAConformanceLevel,
)
from tests.fixtures.reading import page_widths
from tests.fixtures.sample_pdfs import SamplePdfFixtures

REAL = Path(__file__).parent / "fixtures" / "real" / "files"


def output_intent(content: bytes) -> str:
    with pikepdf.open(io.BytesIO(content)) as pdf:
        return str(pdf.Root.OutputIntents[0].S)


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Generate a clean 2-page test PDF."""
    return SamplePdfFixtures.create_multi_page_pdf(2)


@pytest.fixture
def image_heavy_pdf_bytes() -> bytes:
    """Generate a PDF containing an embedded raster image stream."""
    raw_img = (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xdb\x00C\x00\x08"
        b"\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13"
        b"\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342"
        b"\xff\xc0\x00\x0b\x08\x00\x0a\x00\x0a\x01\x01\x11\x00\xff\xc4\x00\x1f\x00\x00\x01"
        b"\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05"
        b"\x06\x07\x08\t\n\x0b\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9"
    )
    img_obj = (
        f"4 0 obj\n<< /Type /XObject /Subtype /Image /Width 10 /Height 10 "
        f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
        f"/Length {len(raw_img)} >>\nstream\n".encode("ascii")
        + raw_img
        + b"\nendstream\nendobj\n"
    )

    header = b"%PDF-1.7\n"
    cat = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    pages = b"2 0 obj\n<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\nendobj\n"
    page = (
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
        b"/Resources << /XObject << /Im1 4 0 R >> >> >>\nendobj\n"
    )

    body = header + cat + pages + page + img_obj
    trailer = (
        b"xref\n0 5\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n"
        b"0000000115 00000 n \n0000000234 00000 n \ntrailer\n"
        + f"<< /Size 5 /Root 1 0 R >>\nstartxref\n{len(body)}\n%%EOF\n".encode("ascii")
    )
    return body + trailer


# ------------------------------------------------------------------------------
# Feature A: Advanced PDF Compression Tests
# ------------------------------------------------------------------------------


def test_compression_recommended_profile(sample_pdf_bytes: bytes) -> None:
    opt_bytes, report = PdfCompressionEngine.compress(sample_pdf_bytes)

    assert len(opt_bytes) > 0
    assert opt_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in opt_bytes
    assert report.isValidated is True
    assert report.compressionProfile == "recommended"
    assert report.optimizedSizeBytes == len(opt_bytes)
    assert report.originalSizeBytes == len(sample_pdf_bytes)


def test_compression_high_quality_profile(sample_pdf_bytes: bytes) -> None:
    params = CompressionParameters(profile=CompressionProfile.HIGH_QUALITY)
    opt_bytes, report = PdfCompressionEngine.compress(sample_pdf_bytes, params)

    assert len(opt_bytes) > 0
    assert report.compressionProfile == "high_quality"
    assert report.isValidated is True


def test_compression_maximum_profile() -> None:
    sample_pdf_bytes = (REAL / "report.pdf").read_bytes()
    params = CompressionParameters(profile=CompressionProfile.MAXIMUM)
    opt_bytes, report = PdfCompressionEngine.compress(sample_pdf_bytes, params)

    assert len(opt_bytes) > 0
    assert report.compressionProfile == "maximum"
    assert len(report.qualityWarnings) > 0
    has_lossy_warn = any(
        "lossy" in w.lower() or "visual" in w.lower() for w in report.qualityWarnings
    )
    assert has_lossy_warn is True


def test_compression_preserves_page_invariants(sample_pdf_bytes: bytes) -> None:
    opt_bytes, report = PdfCompressionEngine.compress(sample_pdf_bytes)
    assert report.isValidated is True
    assert len(page_widths(opt_bytes)) == 2


def test_compression_signature_warning() -> None:
    signed_pdf = PdfSignatureEngine.sign_digitally(
        (REAL / "links.pdf").read_bytes(), DigitalSignatureOptions(signerName="Tester")
    )
    opt_bytes, report = PdfCompressionEngine.compress(
        signed_pdf, CompressionParameters(profile=CompressionProfile.MAXIMUM)
    )

    assert len(opt_bytes) < len(signed_pdf)
    assert report.hasSignatures is True
    assert report.signatureWarning is not None
    assert "invalidates" in report.signatureWarning.lower()


# ------------------------------------------------------------------------------
# Feature B: PDF/A Archival Conversion & Validation Tests
# ------------------------------------------------------------------------------


def test_pdfa_conversion_and_validation_1b(sample_pdf_bytes: bytes) -> None:
    pdfa_bytes, report, warnings = PdfArchivalEngine.convert_to_pdfa(
        sample_pdf_bytes,
        conformance_level=PdfAConformanceLevel.PDFA_1B,
    )

    assert pdfa_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdfa_bytes
    assert b"/GTS_PDFA1" in pdfa_bytes
    assert b"pdfaid:part" in pdfa_bytes
    assert report.isCompliant is True
    assert report.status == "PASSED"
    assert report.conformanceLevel == "PDF/A-1b"


def test_pdfa_conversion_and_validation_2b(sample_pdf_bytes: bytes) -> None:
    pdfa_bytes, report, warnings = PdfArchivalEngine.convert_to_pdfa(
        sample_pdf_bytes,
        conformance_level=PdfAConformanceLevel.PDFA_2B,
    )

    assert output_intent(pdfa_bytes) == "/GTS_PDFA1"
    assert report.isCompliant is True
    assert report.status == "PASSED"


def test_pdfa_conversion_and_validation_3b(sample_pdf_bytes: bytes) -> None:
    pdfa_bytes, report, warnings = PdfArchivalEngine.convert_to_pdfa(
        sample_pdf_bytes,
        conformance_level=PdfAConformanceLevel.PDFA_3B,
    )

    assert output_intent(pdfa_bytes) == "/GTS_PDFA1"
    assert report.isCompliant is True
    assert report.status == "PASSED"


def test_pdfa_validation_detects_prohibited_javascript() -> None:
    bad_pdf = (
        b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R /OutputIntents [ 4 0 R ] >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
        b"/AA << /O << /S /JavaScript /JS (app.alert('evil');) >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Type /OutputIntent /S /GTS_PDFA1 "
        b"/OutputConditionIdentifier (sRGB) >>\nendobj\n"
        b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n300\n%%EOF\n"
    )
    # veraPDF does not look for scripts in a file whose cross-reference table is broken
    whole = io.BytesIO()
    with pikepdf.open(io.BytesIO(bad_pdf)) as pdf:
        pdf.save(whole)
    report = PdfAValidator.validate(whole.getvalue(), target_level=PdfAConformanceLevel.PDFA_1B)

    assert report.isCompliant is False
    assert report.status == "FAILED"
    assert any(c.rule.startswith("6.6.1") and not c.passed for c in report.checks)


# ------------------------------------------------------------------------------
# Feature C & D: PDF Accessibility Inspection & Remediation Tests
# ------------------------------------------------------------------------------


def test_accessibility_inspection_untagged_document(sample_pdf_bytes: bytes) -> None:
    resp = PdfAccessibilityEngine.inspect(sample_pdf_bytes)

    assert resp.isTagged is False
    assert resp.hasTitle is True
    assert resp.hasLanguage is False
    assert resp.overallScore < 85
    assert resp.complianceEstimate in ("Non-compliant", "Partially compliant")
    assert len(resp.findings) > 0

    error_findings = [f for f in resp.findings if f.severity == AccessibilityFindingSeverity.ERROR]
    assert len(error_findings) >= 1

    # Test completely untitled & untagged document
    raw_untagged = (
        b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] >>\nendobj\n"
        b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n250\n%%EOF\n"
    )
    resp2 = PdfAccessibilityEngine.inspect(raw_untagged)
    assert resp2.hasTitle is False


def test_accessibility_remediation_sets_title_and_language(sample_pdf_bytes: bytes) -> None:
    remediated_bytes, applied, updated = PdfAccessibilityEngine.remediate(
        sample_pdf_bytes,
        title="Quarterly Privacy Audit Report",
        language="en-US",
    )

    assert remediated_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in remediated_bytes
    assert "title" in updated
    assert "language" in updated
    assert len(applied) == 2

    # Re-inspect to verify improvement
    post_insp = PdfAccessibilityEngine.inspect(remediated_bytes)
    assert post_insp.hasTitle is True
    assert post_insp.title == "Quarterly Privacy Audit Report"
    assert post_insp.hasLanguage is True
    assert post_insp.language == "en-US"
    assert post_insp.overallScore > 0


def test_accessibility_remediation_form_labels(sample_pdf_bytes: bytes) -> None:
    # Document with AcroForm field missing /TU
    form_pdf = (
        b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R "
        b"/AcroForm << /Fields [ 4 0 R ] >> >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] >>\nendobj\n"
        b"4 0 obj\n<< /FT /Tx /T (ApplicantEmail) /V (user@example.com) >>\nendobj\n"
        b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n300\n%%EOF\n"
    )

    remediated, applied, updated = PdfAccessibilityEngine.remediate(
        form_pdf,
        form_field_labels={"ApplicantEmail": "Enter your work or personal email address"},
    )

    with pikepdf.open(io.BytesIO(remediated)) as pdf:
        label = str(pdf.Root.AcroForm.Fields[0].TU)
    assert label == "Enter your work or personal email address"
    assert updated.get("remediatedFormFields") == 1


# ------------------------------------------------------------------------------
# Feature E: Optimization Analysis Tests
# ------------------------------------------------------------------------------


def test_optimization_analysis(image_heavy_pdf_bytes: bytes) -> None:
    analysis = PdfOptimizationAnalysisEngine.analyze(image_heavy_pdf_bytes)

    assert analysis.pageCount == 1
    assert analysis.imageCount == 1
    assert analysis.estimatedImageBytes > 0
    assert analysis.hasSignatures is False
    assert len(analysis.opportunities) > 0
    assert len(analysis.summary) > 0


# ------------------------------------------------------------------------------
# REST API Endpoints Integration Tests
# ------------------------------------------------------------------------------


def test_api_optimization_endpoints(client: TestClient, sample_pdf_bytes: bytes) -> None:
    # 1. Upload sample PDF
    files = {"file": ("test_doc.pdf", sample_pdf_bytes, "application/pdf")}
    upload_res = client.post("/api/v1/files/upload", files=files)
    assert upload_res.status_code == 201
    file_id = upload_res.json()["fileId"]

    # 2. POST /api/v1/optimization/analyze
    analyze_res = client.post("/api/v1/optimization/analyze", json={"fileId": file_id})
    assert analyze_res.status_code == 200
    a_data = analyze_res.json()
    assert a_data["pageCount"] == 2
    assert "opportunities" in a_data

    # 3. POST /api/v1/optimization/compress
    compress_res = client.post(
        "/api/v1/optimization/compress",
        json={"fileId": file_id, "parameters": {"profile": "recommended"}},
    )
    assert compress_res.status_code == 200
    c_data = compress_res.json()
    assert "outputFileId" in c_data
    assert c_data["report"]["compressionProfile"] == "recommended"

    # 4. POST /api/v1/optimization/pdfa/convert
    pdfa_res = client.post(
        "/api/v1/optimization/pdfa/convert",
        json={"fileId": file_id, "conformanceLevel": "PDF/A-1b"},
    )
    assert pdfa_res.status_code == 200
    p_data = pdfa_res.json()
    assert p_data["conformanceLevel"] == "PDF/A-1b"
    assert p_data["validation"]["status"] == "PASSED"

    # 5. POST /api/v1/optimization/pdfa/validate
    val_res = client.post(
        "/api/v1/optimization/pdfa/validate",
        json={"fileId": file_id, "conformanceLevel": "PDF/A-1b"},
    )
    assert val_res.status_code == 200
    assert "checks" in val_res.json()

    # 6. POST /api/v1/optimization/accessibility/inspect
    acc_res = client.post(
        "/api/v1/optimization/accessibility/inspect",
        json={"fileId": file_id},
    )
    assert acc_res.status_code == 200
    acc_data = acc_res.json()
    assert "overallScore" in acc_data
    assert "findings" in acc_data

    # 7. POST /api/v1/optimization/accessibility/remediate
    rem_res = client.post(
        "/api/v1/optimization/accessibility/remediate",
        json={
            "fileId": file_id,
            "title": "Remediated Document Title",
            "language": "en-GB",
        },
    )
    assert rem_res.status_code == 200
    rem_data = rem_res.json()
    assert "outputFileId" in rem_data
    assert len(rem_data["appliedRemediations"]) == 2
