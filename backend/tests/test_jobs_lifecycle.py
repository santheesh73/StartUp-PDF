import io
import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.api.v1.endpoints.jobs import _job_store
from app.schemas.job import JobResponse, JobStatus
from tests.fixtures.sample_pdfs import SamplePdfFixtures


def test_job_idempotency_key_deduplication(client: TestClient) -> None:
    # 1. Upload a file
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    up_res = client.post(
        "/api/v1/files/upload",
        files={"file": ("page.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert up_res.status_code == 201
    file_id = up_res.json()["fileId"]

    # 2. Submit job with Idempotency-Key
    idem_key = f"idem-{uuid.uuid4()}"
    job_payload = {
        "toolId": "rotate-pdf",
        "parameters": {"angle": 90},
        "files": [{"fileId": file_id, "filename": "page.pdf"}],
    }

    res1 = client.post(
        "/api/v1/jobs",
        json=job_payload,
        headers={"Idempotency-Key": idem_key},
    )
    assert res1.status_code == 202
    job_id_1 = res1.json()["jobId"]

    # 3. Repeat submission with identical Idempotency-Key
    res2 = client.post(
        "/api/v1/jobs",
        json=job_payload,
        headers={"Idempotency-Key": idem_key},
    )
    assert res2.status_code == 202
    job_id_2 = res2.json()["jobId"]

    # Both requests must return the same job ID
    assert job_id_1 == job_id_2


def test_job_invalid_file_reference_rejected(client: TestClient) -> None:
    non_existent_file = str(uuid.uuid4())
    job_payload = {
        "toolId": "rotate-pdf",
        "parameters": {"angle": 90},
        "files": [{"fileId": non_existent_file, "filename": "ghost.pdf"}],
    }

    res = client.post("/api/v1/jobs", json=job_payload)
    assert res.status_code == 400
    data = res.json()
    assert data["code"] == "INVALID_FILE_REFERENCE"


def test_download_endpoint_conflict_on_incomplete_job(client: TestClient) -> None:
    job_id = uuid.uuid4()
    queued_job = JobResponse(
        jobId=job_id,
        toolId="rotate-pdf",
        status=JobStatus.QUEUED,
        progressPercent=0,
        createdAt=datetime.now(UTC),
    )
    _job_store[job_id] = queued_job

    res = client.get(f"/api/v1/jobs/{job_id}/download")
    assert res.status_code == 409
    assert res.json()["code"] == "CONFLICT"


def test_download_nonexistent_job_returns_404(client: TestClient) -> None:
    random_id = uuid.uuid4()
    res = client.get(f"/api/v1/jobs/{random_id}/download")
    assert res.status_code == 404
    assert res.json()["code"] == "RESOURCE_NOT_FOUND"
