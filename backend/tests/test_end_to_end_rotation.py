import io
import time

from fastapi.testclient import TestClient

from app.engines.adapters.standard_engine import StandardPdfEngine
from tests.fixtures.sample_pdfs import SamplePdfFixtures


def test_end_to_end_pdf_upload_rotate_and_download(client: TestClient) -> None:
    """Full vertical slice:

    1. Upload valid 3-page PDF fixture.
    2. Submit rotate-pdf job with angle 90 degrees on page 2.
    3. Poll job to completion (status: succeeded).
    4. Retrieve result metadata via /jobs/{job_id}/result.
    5. Download output artifact via /jobs/{job_id}/download.
    6. Reopen downloaded artifact with StandardPdfEngine.inspect_pdf.
    7. Prove output invariants:
       - Output page count == 3.
       - Page 1 rotation == 0.
       - Page 2 rotation == 90.
       - Page 3 rotation == 0.
    8. Verify original uploaded document was not mutated (read-only invariance).
    """
    engine = StandardPdfEngine()

    # 1. Generate multi-page fixture: 3 pages with [0, 0, 0] rotations
    original_pdf_bytes = SamplePdfFixtures.create_multi_page_pdf(3)
    orig_inspection = engine.inspect_pdf(original_pdf_bytes)
    assert orig_inspection["pageCount"] == 3
    assert orig_inspection["pageRotations"] == [0, 0, 0]

    # 2. Upload file via /api/v1/files/upload
    upload_res = client.post(
        "/api/v1/files/upload",
        files={"file": ("contract_pages.pdf", io.BytesIO(original_pdf_bytes), "application/pdf")},
        headers={"X-Correlation-ID": "e2e-corr-001"},
    )
    assert upload_res.status_code == 201
    upload_data = upload_res.json()
    file_id = upload_data["fileId"]
    assert upload_data["filename"] == "contract_pages.pdf"
    assert upload_data["sizeBytes"] == len(original_pdf_bytes)

    # 3. Submit real processing job for rotate-pdf (angle: 90, pages: [2])
    job_payload = {
        "toolId": "rotate-pdf",
        "parameters": {"angle": 90, "pages": [2]},
        "files": [{"fileId": file_id, "filename": "contract_pages.pdf"}],
        "idempotencyKey": "e2e-idem-rotation-001",
        "correlationId": "e2e-corr-001",
    }
    submit_res = client.post("/api/v1/jobs", json=job_payload)
    assert submit_res.status_code == 202
    job_id = submit_res.json()["jobId"]

    # 4. Poll job status until terminal state
    max_retries = 30
    poll_res = client.get(f"/api/v1/jobs/{job_id}")
    assert poll_res.status_code == 200
    job_state = poll_res.json()

    # In synchronous TestClient environment, worker task completes very rapidly
    attempts = 0
    while job_state["status"] in ("queued", "processing") and attempts < max_retries:
        time.sleep(0.05)
        poll_res = client.get(f"/api/v1/jobs/{job_id}")
        job_state = poll_res.json()
        attempts += 1

    assert job_state["status"] == "succeeded", f"Job failed or timed out: {job_state}"
    assert job_state["progressPercent"] == 100
    assert job_state["completedAt"] is not None
    assert job_state["result"] is not None

    # 5. Retrieve result metadata via /api/v1/jobs/{job_id}/result
    result_meta_res = client.get(f"/api/v1/jobs/{job_id}/result")
    assert result_meta_res.status_code == 200
    result_meta = result_meta_res.json()
    assert result_meta["status"] == "succeeded"
    assert result_meta["result"]["downloadUrl"] == f"/api/v1/jobs/{job_id}/download"
    assert "rotatedPages" in result_meta["result"]["metadata"]
    assert result_meta["result"]["metadata"]["rotatedPages"] == [2]

    # 6. Download the generated output PDF
    download_res = client.get(f"/api/v1/jobs/{job_id}/download")
    assert download_res.status_code == 200
    assert download_res.headers["content-type"] == "application/pdf"
    assert "attachment; filename=" in download_res.headers["content-disposition"]
    downloaded_bytes = download_res.content
    assert len(downloaded_bytes) > 100

    # 7. Deep invariant validation on downloaded output
    out_inspection = engine.inspect_pdf(downloaded_bytes)
    assert out_inspection["pageCount"] == 3
    # Page 1: 0, Page 2: 90, Page 3: 0
    assert out_inspection["pageRotations"] == [0, 90, 0]

    # 8. Non-destructive invariance: verify original input fixture bytes still parse identically
    post_inspection = engine.inspect_pdf(original_pdf_bytes)
    assert post_inspection["pageCount"] == 3
    assert post_inspection["pageRotations"] == [0, 0, 0]
