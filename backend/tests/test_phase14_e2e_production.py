"""Phase 14 End-to-End User Acceptance, Security Hardening & Production Readiness Tests."""

import time

from fastapi.testclient import TestClient

from tests.fixtures.sample_pdfs import SamplePdfFixtures


def _upload_sample(client: TestClient, filename: str = "e2e_doc.pdf", pages: int = 2) -> str:
    pdf_bytes = SamplePdfFixtures.create_multi_page_pdf(pages)
    res = client.post(
        "/api/v1/files/upload",
        files={"file": (filename, pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 201
    return str(res.json()["fileId"])


def _run_job_and_download(
    client: TestClient,
    tool_id: str,
    file_ids: list[str],
    parameters: dict[str, object] | None = None,
) -> bytes:
    create_res = client.post(
        "/api/v1/jobs",
        json={
            "toolId": tool_id,
            "files": [{"fileId": fid, "filename": "input.pdf"} for fid in file_ids],
            "parameters": parameters or {},
        },
    )
    assert create_res.status_code == 202, create_res.text
    job_id = create_res.json()["jobId"]

    for _ in range(600):
        status_res = client.get(f"/api/v1/jobs/{job_id}")
        assert status_res.status_code == 200
        status = status_res.json()["status"]
        if status in ("succeeded", "completed"):
            break
        if status in ("failed", "cancelled", "expired"):
            raise AssertionError(f"Job {tool_id} failed: {status_res.json()}")
        time.sleep(0.05)
    else:
        raise AssertionError(f"Job {tool_id} timed out")

    dl_res = client.get(f"/api/v1/jobs/{job_id}/download")
    assert dl_res.status_code == 200
    assert dl_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert dl_res.content.startswith(b"%PDF-")
    return dl_res.content


def test_health_liveness_and_readiness_probes(client: TestClient) -> None:
    live = client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "alive"

    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.json()["storageWritable"] is True
    assert ready.json()["pdfEngineAvailable"] is True

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["engines"]["storage"] == "available"
    assert health.json()["engines"]["pdf_core"] == "available"


def test_security_headers_present_on_api_responses(client: TestClient) -> None:
    res = client.get("/api/v1/tools")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "no-store" in (res.headers.get("Cache-Control") or "")


def test_e2e_multi_document_workflows(client: TestClient) -> None:
    f1 = _upload_sample(client, "doc1.pdf", pages=2)

    rotated = _run_job_and_download(client, "rotate-pdf", [f1], {"angle": 90})
    assert b"/Rotate 90" in rotated

    removed = _run_job_and_download(client, "remove-pages", [f1], {"pages": [1]})
    assert b"%%EOF" in removed

    extracted = _run_job_and_download(client, "extract-pages", [f1], {"pages": [2]})
    assert b"%%EOF" in extracted

    organized = _run_job_and_download(client, "organize-pages", [f1], {"order": [2, 1]})
    assert b"%%EOF" in organized


def test_e2e_direct_output_download_phase13_and_upload_protection(client: TestClient) -> None:
    file_id = _upload_sample(client, "compress_me.pdf", pages=2)

    # Raw upload files must NOT be downloadable via /files/{id}/download
    forbidden = client.get(f"/api/v1/files/{file_id}/download")
    assert forbidden.status_code == 403

    # Compress PDF -> download via /files/{outputFileId}/download AND /jobs/{outputFileId}/download
    comp = client.post(
        "/api/v1/optimization/compress",
        json={"fileId": file_id, "parameters": {"profile": "recommended"}},
    )
    assert comp.status_code == 200
    out_id = comp.json()["outputFileId"]

    dl_files = client.get(f"/api/v1/files/{out_id}/download")
    assert dl_files.status_code == 200
    assert dl_files.content.startswith(b"%PDF-")

    dl_jobs = client.get(f"/api/v1/jobs/{out_id}/download")
    assert dl_jobs.status_code == 200
    assert dl_jobs.content == dl_files.content

    # PDF/A convert -> download
    pdfa = client.post(
        "/api/v1/optimization/pdfa/convert",
        json={"fileId": file_id, "conformanceLevel": "PDF/A-1b"},
    )
    assert pdfa.status_code == 200
    pdfa_id = pdfa.json()["outputFileId"]
    dl_pdfa = client.get(f"/api/v1/files/{pdfa_id}/download")
    assert dl_pdfa.status_code == 200
    assert b"/GTS_PDFA1" in dl_pdfa.content


def test_negative_upload_and_path_traversal_validation(client: TestClient) -> None:
    empty_res = client.post(
        "/api/v1/files/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_res.status_code == 400
    assert empty_res.json()["code"] == "EMPTY_FILE"

    bad_pdf = client.post(
        "/api/v1/files/upload",
        files={"file": ("fake.pdf", b"not a real pdf document payload at all", "application/pdf")},
    )
    assert bad_pdf.status_code == 400
    assert bad_pdf.json()["code"] == "INVALID_PDF"

    traversal = client.post(
        "/api/v1/files/upload",
        files={
            "file": (
                "../../etc/evil.pdf",
                SamplePdfFixtures.create_multi_page_pdf(1),
                "application/pdf",
            )
        },
    )
    assert traversal.status_code == 201
    assert traversal.json()["filename"] == "evil.pdf"
