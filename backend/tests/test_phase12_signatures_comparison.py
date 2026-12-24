"""Comprehensive Phase 12 Test Suite.

Covers:
1. Feature A: Sign PDF (Visual signatures, detached PKCS#7 CMS digital signing,
   X.509 certificate generation and inspection, signature verification, tamper detection).
2. Feature B: Compare PDF (Dual-document structural, text sequence matching,
   geometry deltas, executive summary, and PDF report generation).
3. Feature C: Document Security Inspection (Permissions mask decoding, active
   content detection: JavaScript, Launch actions, EmbeddedFiles, URIs).
4. FastAPI Endpoints (/api/v1/signatures/*, /api/v1/documents/compare,
   /api/v1/documents/security/inspect) and StandardPdfEngine integration.
"""

from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_storage
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.security.comparison import PdfComparisonEngine
from app.engines.security.inspection import PdfSecurityInspectionEngine
from app.engines.security.signatures import (
    DigitalSignatureOptions,
    PdfSignatureEngine,
    VisualSignatureOptions,
)
from app.main import app
from app.storage.local_storage import LocalStorage
from tests.fixtures.reading import text_of
from tests.fixtures.writer import serialize_pdf


def _make_sample_pdf(text: str = "Confidential Startup-PDF Document", pages: int = 1) -> bytes:
    """Generate a clean synthetic ISO 32000-1 compliant PDF for security tests."""
    objects: dict[int, tuple[int, bytes]] = {}

    objects[1] = (
        0,
        b"<< /Title (Security Test Document) /Author (Startup-PDF Engine) "
        b"/CreationDate (D:20261121120000Z) >>",
    )

    page_ids = list(range(3, 3 + pages))
    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[2] = (
        0,
        f"<< /Type /Pages /Kids [ {kids_str} ] /Count {pages} >>".encode("ascii"),
    )

    content_id = 3 + pages
    stream_data = f"BT /F1 12 Tf 72 700 Td ({text}) Tj ET".encode("latin-1")
    objects[content_id] = (
        0,
        f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
        + stream_data
        + b"\nendstream",
    )

    font_id = content_id + 1
    objects[font_id] = (
        0,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    )

    for pid in page_ids:
        objects[pid] = (
            0,
            f"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("ascii"),
        )

    catalog_id = font_id + 1
    objects[catalog_id] = (
        0,
        b"<< /Type /Catalog /Pages 2 0 R >>",
    )

    return serialize_pdf(objects, catalog_id=catalog_id, info_id=1)


# ==============================================================================
# Feature A Tests: Sign PDF (Visual & Digital Signatures)
# ==============================================================================


def test_generate_and_parse_test_certificate() -> None:
    """Verify ephemeral X.509 RSA test certificate generation and metadata parsing."""
    common_name = "Legal Compliance Signer"
    cert_pem, key_pem = PdfSignatureEngine.generate_test_certificate(common_name=common_name)

    assert b"BEGIN CERTIFICATE" in cert_pem
    assert b"END CERTIFICATE" in cert_pem
    assert b"BEGIN RSA PRIVATE KEY" in key_pem or b"BEGIN PRIVATE KEY" in key_pem

    info = PdfSignatureEngine.parse_certificate_info(cert_pem)
    assert common_name in info["subject"]
    assert "Startup-PDF" in info["issuer"]
    assert info["isExpired"] is False
    assert info["serialNumber"] is not None


def test_visual_signature_placement() -> None:
    """Verify visual signature mark stamping preserves valid PDF structure."""
    pdf = _make_sample_pdf("Visual Signature Contract Agreement")
    opts = VisualSignatureOptions(
        pageNumber=1,
        x=72.0,
        y=150.0,
        width=180.0,
        height=60.0,
        signatureType="typed",
        signerName="Jane Doe, VP Engineering",
    )

    signed_bytes = PdfSignatureEngine.sign_visually(pdf, opts)
    assert signed_bytes.startswith(b"%PDF-")
    assert "Jane Doe, VP Engineering" in text_of(signed_bytes)
    assert signed_bytes.rstrip().endswith(b"%%EOF")


def test_digital_signature_and_verification() -> None:
    """Verify ISO 32000-1 detached PKCS#7 CMS digital signing and verification."""
    pdf = _make_sample_pdf("Non-Disclosure Agreement")
    cert_pem, key_pem = PdfSignatureEngine.generate_test_certificate("Chief Executive Officer")

    opts = DigitalSignatureOptions(
        signerName="Chief Executive Officer",
        reason="Approved and Executed",
        location="Berlin, Germany",
        contactInfo="ceo@startup-pdf.local",
        certPemOrDer=cert_pem,
        keyPemOrDer=key_pem,
    )

    signed_pdf = PdfSignatureEngine.sign_digitally(pdf, opts)

    # Validate signature structure
    assert signed_pdf.startswith(b"%PDF-")
    assert b"/Type /Sig" in signed_pdf
    assert b"/ByteRange" in signed_pdf
    assert b"/Filter /Adobe.PPKLite" in signed_pdf
    assert b"/SubFilter /ETSI.CAdES.detached" in signed_pdf or (
        b"/SubFilter /adbe.pkcs7.detached" in signed_pdf
    )
    assert signed_pdf.rstrip().endswith(b"%%EOF")

    # Verify signatures on unmodified document
    res = PdfSignatureEngine.verify_signatures(signed_pdf)
    assert res.totalSignatures == 1
    assert res.hasValidSignatures is True
    assert res.hasTamperedSignatures is False
    assert len(res.signatures) == 1

    sig = res.signatures[0]
    assert sig.signerName == "Chief Executive Officer"
    assert sig.reason == "Approved and Executed"
    assert sig.location == "Berlin, Germany"
    assert sig.isValid is True
    assert sig.isTampered is False
    assert sig.certExpired is False
    assert sig.certSubject is not None


def test_digital_signature_tamper_detection() -> None:
    """Verify cryptographic digest recalculation detects post-signature document tampering."""
    pdf = _make_sample_pdf("Sensitive Financial Report")
    cert_pem, key_pem = PdfSignatureEngine.generate_test_certificate("Finance Director")

    opts = DigitalSignatureOptions(
        signerName="Finance Director",
        reason="Financial Audit Certification",
        certPemOrDer=cert_pem,
        keyPemOrDer=key_pem,
    )

    signed_pdf = PdfSignatureEngine.sign_digitally(pdf, opts)

    # Tamper with the PDF content bytes in the signed range
    assert b"Sensitive Financial Report" in signed_pdf
    tampered_pdf = signed_pdf.replace(
        b"Sensitive Financial Report",
        b"Tampered Financial Report!",
        1,
    )

    res = PdfSignatureEngine.verify_signatures(tampered_pdf)
    assert res.totalSignatures == 1
    assert res.hasValidSignatures is False
    assert res.hasTamperedSignatures is True
    assert res.signatures[0].isValid is False
    assert res.signatures[0].isTampered is True


# ==============================================================================
# Feature B Tests: Compare PDF (Dual-Document Revision Analysis)
# ==============================================================================


def test_compare_identical_documents() -> None:
    """Verify document comparison on identical documents yields 100% similarity."""
    pdf1 = _make_sample_pdf("Standard Employment Terms Page 1", pages=1)
    pdf2 = _make_sample_pdf("Standard Employment Terms Page 1", pages=1)

    report = PdfComparisonEngine.compare_documents(
        pdf1,
        pdf2,
        doc1_filename="terms_v1.pdf",
        doc2_filename="terms_v2.pdf",
    )

    assert report.doc1PageCount == 1
    assert report.doc2PageCount == 1
    assert report.overallSimilarityPercent == 100.0
    assert report.identicalPagesCount == 1
    assert report.modifiedPagesCount == 0
    assert report.addedPagesCount == 0
    assert report.removedPagesCount == 0
    assert len(report.pages) == 1
    assert report.pages[0].status == "identical"
    assert report.pages[0].similarityPercent == 100.0
    assert report.pages[0].textDifferencesCount == 0


def test_compare_modified_documents() -> None:
    """Verify line-by-line diff extraction on modified text content."""
    pdf1 = _make_sample_pdf("Original clause: payment within 30 days.")
    pdf2 = _make_sample_pdf("Revised clause: payment within 15 days immediately.")

    report = PdfComparisonEngine.compare_documents(
        pdf1,
        pdf2,
        doc1_filename="contract_old.pdf",
        doc2_filename="contract_new.pdf",
    )

    assert report.overallSimilarityPercent < 100.0
    assert report.identicalPagesCount == 0
    assert report.modifiedPagesCount == 1
    assert len(report.pages) == 1
    p = report.pages[0]
    assert p.status == "modified"
    assert p.textDifferencesCount > 0
    assert any(c.diffType in ("modified", "removed", "added") for c in p.textDiffs)


def test_compare_page_count_difference() -> None:
    """Verify comparison accurately reports added or removed pages."""
    pdf1 = _make_sample_pdf("Page 1 Content", pages=1)
    pdf2 = _make_sample_pdf("Page 1 Content", pages=2)

    report = PdfComparisonEngine.compare_documents(
        pdf1,
        pdf2,
        doc1_filename="short.pdf",
        doc2_filename="long.pdf",
    )

    assert report.doc1PageCount == 1
    assert report.doc2PageCount == 2
    assert report.addedPagesCount == 1
    assert len(report.pages) == 2
    assert report.pages[1].status == "added"
    assert report.pages[1].pageNumberDoc1 is None
    assert report.pages[1].pageNumberDoc2 == 2


def test_comparison_report_pdf_generation() -> None:
    """Verify generation of printable summary PDF comparison report."""
    pdf1 = _make_sample_pdf("Doc 1")
    pdf2 = _make_sample_pdf("Doc 2 modified")

    report = PdfComparisonEngine.compare_documents(pdf1, pdf2)
    report_pdf = PdfComparisonEngine.generate_report_pdf(report, pdf1, pdf2)

    assert report_pdf.startswith(b"%PDF-")
    text = text_of(report_pdf).lower()
    assert "comparison report" in text
    assert "similar" in text
    assert report_pdf.rstrip().endswith(b"%%EOF")


# ==============================================================================
# Feature C Tests: Document Security Inspection
# ==============================================================================


def test_security_inspection_clean_document() -> None:
    """Verify clean document has unencrypted status and empty threat indicators."""
    pdf = _make_sample_pdf("Clean Document Free of Active Code")
    report = PdfSecurityInspectionEngine.inspect_security(pdf)

    assert report.isEncrypted is False
    assert report.encryptionAlgorithm is None
    assert report.permissions.canPrint is True
    assert report.permissions.canModify is True
    assert report.activeContent.hasJavascript is False
    assert report.activeContent.hasLaunchActions is False
    assert report.activeContent.hasEmbeddedFiles is False
    assert report.activeContent.hasExternalUris is False
    assert report.isSafeVerdict is True


def test_security_inspection_active_content_detection() -> None:
    """Verify structural detection of JavaScript and /Launch actions without execution."""
    # Synthetic PDF embedding /JavaScript and /Launch action dictionaries
    raw_pdf = (
        b"%PDF-1.7\n"
        b"1 0 obj\n"
        b"<< /Type /Catalog /Pages 2 0 R /OpenAction 4 0 R >>\n"
        b"endobj\n"
        b"2 0 obj\n"
        b"<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\n"
        b"endobj\n"
        b"3 0 obj\n"
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\n"
        b"endobj\n"
        b"4 0 obj\n"
        b"<< /S /Launch /F (cmd.exe) /P (/c echo Malicious) >>\n"
        b"endobj\n"
        b"5 0 obj\n"
        b"<< /Type /Action /S /JavaScript /JS (app.alert('Injected script');) >>\n"
        b"endobj\n"
        b"6 0 obj\n"
        b"<< /Type /Filespec /EF << /F 7 0 R >> >>\n"
        b"endobj\n"
        b"7 0 obj\n"
        b"<< /Type /EmbeddedFile /Length 12 >>\n"
        b"stream\n"
        b"payload_data\n"
        b"endstream\n"
        b"endobj\n"
        b"8 0 obj\n"
        b"<< /Type /Annot /Subtype /Link /A << /S /URI /URI (https://malicious.example.com) >> >>\n"
        b"endobj\n"
        b"xref\n"
        b"0 9\n"
        b"0000000000 65535 f \n"
        b"0000000010 00000 n \n"
        b"0000000075 00000 n \n"
        b"0000000130 00000 n \n"
        b"0000000200 00000 n \n"
        b"0000000270 00000 n \n"
        b"0000000350 00000 n \n"
        b"0000000410 00000 n \n"
        b"0000000490 00000 n \n"
        b"trailer\n"
        b"<< /Size 9 /Root 1 0 R >>\n"
        b"startxref\n"
        b"580\n"
        b"%%EOF\n"
    )

    report = PdfSecurityInspectionEngine.inspect_security(raw_pdf)

    # Active content indicators detected structurally
    assert report.activeContent.hasJavascript is True
    assert report.activeContent.hasLaunchActions is True
    assert report.activeContent.hasEmbeddedFiles is True
    assert report.activeContent.hasExternalUris is True
    assert report.isSafeVerdict is False

    # Check risk indicators
    risk_titles = [r.title for r in report.riskIndicators]
    assert any("/Launch" in t for t in risk_titles)
    assert any("/JavaScript" in t for t in risk_titles)
    assert any("/EmbeddedFiles" in t for t in risk_titles)
    assert any("/URI" in t for t in risk_titles)


def test_security_inspection_permissions_mask_decoding() -> None:
    """Verify ISO 32000-1 32-bit /P permission bitmask decoding."""
    # -3900 is 0xFFFF_F0C4: print allowed, copy prohibited, modify prohibited
    perms = PdfSecurityInspectionEngine.decode_permissions_mask(-3900)
    assert perms.canPrint is True
    assert perms.canCopy is False
    assert perms.canModify is False

    # Standard permissive mask (-4 or 0xFFFF_FFFC)
    all_perms = PdfSecurityInspectionEngine.decode_permissions_mask(-4)
    assert all_perms.canPrint is True
    assert all_perms.canCopy is True
    assert all_perms.canModify is True
    assert all_perms.canAnnotate is True


# ==============================================================================
# StandardPdfEngine Integration Tests: sign-pdf and compare-pdf
# ==============================================================================


def test_standard_engine_supports_phase12_tools() -> None:
    """Verify StandardPdfEngine supports sign-pdf and compare-pdf."""
    engine = StandardPdfEngine()
    assert engine.supports_tool("sign-pdf") is True
    assert engine.supports_tool("compare-pdf") is True


@pytest.mark.asyncio
async def test_standard_engine_sign_pdf_visual_job(tmp_path: Path) -> None:
    """Verify StandardPdfEngine processes sign-pdf visual job."""
    engine = StandardPdfEngine()
    pdf = _make_sample_pdf("Contract Document")
    in_pdf = tmp_path / "contract.pdf"
    out_pdf = tmp_path / "signed.pdf"
    in_pdf.write_bytes(pdf)

    res = await engine.process_job(
        "sign-pdf",
        [str(in_pdf)],
        str(out_pdf),
        {
            "mode": "visual",
            "visualSignature": {
                "page": 1,
                "x": 72.0,
                "y": 100.0,
                "signatureType": "typed",
                "signerName": "Alice Johnson",
            },
        },
    )

    assert res["toolId"] == "sign-pdf"
    assert out_pdf.is_file()
    signed_bytes = out_pdf.read_bytes()
    assert signed_bytes.startswith(b"%PDF-")
    assert "Alice Johnson" in text_of(signed_bytes)


@pytest.mark.asyncio
async def test_standard_engine_compare_pdf_job(tmp_path: Path) -> None:
    """Verify StandardPdfEngine processes compare-pdf job and returns report PDF."""
    engine = StandardPdfEngine()
    pdf1 = _make_sample_pdf("Version 1 content")
    pdf2 = _make_sample_pdf("Version 2 updated content")
    in1 = tmp_path / "v1.pdf"
    in2 = tmp_path / "v2.pdf"
    out_pdf = tmp_path / "comparison_report.pdf"
    in1.write_bytes(pdf1)
    in2.write_bytes(pdf2)

    res = await engine.process_job(
        "compare-pdf",
        [str(in1), str(in2)],
        str(out_pdf),
        {"generatePdf": True},
    )

    assert res["toolId"] == "compare-pdf"
    assert out_pdf.is_file()
    report_bytes = out_pdf.read_bytes()
    assert report_bytes.startswith(b"%PDF-")
    assert "comparison report" in text_of(report_bytes).lower()


# ==============================================================================
# API Endpoints Integration Tests (TestClient)
# ==============================================================================


@pytest.fixture
def client_with_storage(tmp_path: pytest.TempPathFactory) -> Generator[TestClient, None, None]:
    """Fixture providing TestClient with clean temporary LocalStorage."""
    storage = LocalStorage(str(tmp_path))
    app.dependency_overrides[get_storage] = lambda: storage
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_endpoint_get_self_signed_certificate(client_with_storage: TestClient) -> None:
    """Verify GET /api/v1/signatures/certificate/self-signed endpoint."""
    res = client_with_storage.get(
        "/api/v1/signatures/certificate/self-signed?common_name=Audit%20Test%20Signer"
    )
    assert res.status_code == 200
    data = res.json()
    assert "certPem" in data
    assert "keyPem" in data
    assert data["commonName"] == "Audit Test Signer"
    assert "BEGIN CERTIFICATE" in data["certPem"]


def test_endpoint_sign_and_verify_signatures(client_with_storage: TestClient) -> None:
    """Verify end-to-end signing and verification via API endpoints."""
    # 1. Upload sample PDF
    pdf = _make_sample_pdf("Agreement to be Signed Digitally")
    up_res = client_with_storage.post(
        "/api/v1/files/upload",
        files={"file": ("contract.pdf", pdf, "application/pdf")},
    )
    assert up_res.status_code == 201
    file_id = up_res.json()["fileId"]

    # 2. Sign PDF
    sign_res = client_with_storage.post(
        "/api/v1/signatures/sign",
        json={
            "fileId": file_id,
            "signerName": "General Counsel",
            "reason": "Final Legal Execution",
            "location": "New York, USA",
        },
    )
    assert sign_res.status_code == 200
    sign_data = sign_res.json()
    assert sign_data["isDigitallySigned"] is True
    signed_file_id = sign_data["outputFileId"]

    # 3. Verify signatures on signed file
    verify_res = client_with_storage.post(
        "/api/v1/signatures/verify",
        json={"fileId": signed_file_id},
    )
    assert verify_res.status_code == 200
    v_data = verify_res.json()
    assert v_data["totalSignatures"] == 1
    assert v_data["hasValidSignatures"] is True
    assert v_data["hasTamperedSignatures"] is False
    assert v_data["signatures"][0]["signerName"] == "General Counsel"
    assert v_data["signatures"][0]["isValid"] is True


def test_endpoint_compare_documents(client_with_storage: TestClient) -> None:
    """Verify POST /api/v1/documents/compare endpoint."""
    pdf1 = _make_sample_pdf("Doc 1 clause")
    pdf2 = _make_sample_pdf("Doc 2 modified clause")

    up1 = client_with_storage.post(
        "/api/v1/files/upload",
        files={"file": ("d1.pdf", pdf1, "application/pdf")},
    ).json()
    up2 = client_with_storage.post(
        "/api/v1/files/upload",
        files={"file": ("d2.pdf", pdf2, "application/pdf")},
    ).json()

    res = client_with_storage.post(
        "/api/v1/documents/compare",
        json={
            "doc1FileId": up1["fileId"],
            "doc2FileId": up2["fileId"],
            "doc1Filename": "original.pdf",
            "doc2Filename": "revised.pdf",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["doc1Filename"] == "original.pdf"
    assert data["doc2Filename"] == "revised.pdf"
    assert "overallSimilarityPercent" in data
    assert len(data["pages"]) == 1
    assert data["reportFileId"] is not None


def test_endpoint_inspect_security(client_with_storage: TestClient) -> None:
    """Verify POST /api/v1/documents/security/inspect endpoint."""
    pdf = _make_sample_pdf("Security Audit Target")
    up = client_with_storage.post(
        "/api/v1/files/upload",
        files={"file": ("sec.pdf", pdf, "application/pdf")},
    ).json()

    res = client_with_storage.post(
        "/api/v1/documents/security/inspect",
        json={"fileId": up["fileId"]},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["isEncrypted"] is False
    assert "permissions" in data
    assert "activeContent" in data
    assert data["isSafeVerdict"] is True
    assert len(data["riskIndicators"]) >= 1


def test_endpoint_error_handling_404(client_with_storage: TestClient) -> None:
    """Verify non-existent files return clean 404 responses."""
    missing_id = str(uuid4())

    res1 = client_with_storage.post(
        "/api/v1/signatures/verify",
        json={"fileId": missing_id},
    )
    assert res1.status_code == 404

    res2 = client_with_storage.post(
        "/api/v1/documents/security/inspect",
        json={"fileId": missing_id},
    )
    assert res2.status_code == 404

    res3 = client_with_storage.post(
        "/api/v1/documents/compare",
        json={
            "doc1FileId": missing_id,
            "doc2FileId": missing_id,
        },
    )
    assert res3.status_code == 404
