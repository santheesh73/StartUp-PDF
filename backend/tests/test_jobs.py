from datetime import datetime, timezone
import uuid
from fastapi.testclient import TestClient
from app.api.v1.endpoints.jobs import _job_store
from app.schemas.job import JobResponse, JobResult, JobStatus


def test_create_job_valid_payload(client: TestClient) -> None:
    payload = {
        "toolId": "merge-pdf",
        "parameters": {"preserveBookmarks": True},
        "files": [
            {
                "fileId": str(uuid.uuid4()),
                "filename": "doc1.pdf",
                "sizeBytes": 1024,
                "contentType": "application/pdf",
            },
            {
                "fileId": str(uuid.uuid4()),
                "filename": "doc2.pdf",
                "sizeBytes": 2048,
                "contentType": "application/pdf",
            },
        ],
    }

    response = client.post(
        "/api/v1/jobs",
        json=payload,
        headers={"Idempotency-Key": "test-idem-1", "X-Correlation-ID": "test-corr-1"},
    )
    assert response.status_code == 202

    data = response.json()
    assert "jobId" in data
    assert data["toolId"] == "merge-pdf"
    assert data["status"] == "queued"
    assert data["progressPercent"] == 0
    assert "createdAt" in data

    # Verify that engine under evaluation error note is present
    assert data["error"]["code"] == "ENGINE_UNDER_EVALUATION"
    assert data["error"]["correlationId"] == "test-corr-1"


def test_create_job_missing_files_validation_error(client: TestClient) -> None:
    payload = {
        "toolId": "merge-pdf",
        "parameters": {},
        "files": [],
    }

    response = client.post("/api/v1/jobs", json=payload)
    assert response.status_code == 422
    data = response.json()
    assert data["code"] == "VALIDATION_ERROR"
    assert "message" in data


def test_get_job_workflow_and_cancellation(client: TestClient) -> None:
    # 1. Create a job
    file_id = str(uuid.uuid4())
    create_payload = {
        "toolId": "compress-pdf",
        "parameters": {"level": "medium"},
        "files": [
            {
                "fileId": file_id,
                "filename": "annual_report.pdf",
                "sizeBytes": 5000000,
            }
        ],
    }
    create_res = client.post("/api/v1/jobs", json=create_payload)
    assert create_res.status_code == 202
    job_id = create_res.json()["jobId"]

    # 2. Get the job by ID
    get_res = client.get(f"/api/v1/jobs/{job_id}")
    assert get_res.status_code == 200
    assert get_res.json()["jobId"] == job_id
    assert get_res.json()["toolId"] == "compress-pdf"
    assert get_res.json()["status"] == "queued"

    # 3. Cancel the job
    cancel_res = client.post(f"/api/v1/jobs/{job_id}/cancel")
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"
    assert cancel_res.json()["completedAt"] is not None

    # 4. Repeat cancellation on already terminal job returns current state
    cancel_again = client.post(f"/api/v1/jobs/{job_id}/cancel")
    assert cancel_again.status_code == 200
    assert cancel_again.json()["status"] == "cancelled"


def test_get_job_result_endpoint(client: TestClient) -> None:
    # 1. Nonexistent job -> 404
    non_existent = str(uuid.uuid4())
    res_404 = client.get(f"/api/v1/jobs/{non_existent}/result")
    assert res_404.status_code == 404
    assert res_404.json()["code"] == "RESOURCE_NOT_FOUND"

    # 2. Incomplete (queued) job -> 409 Conflict
    create_payload = {
        "toolId": "rotate-pdf",
        "files": [{"fileId": str(uuid.uuid4()), "filename": "page.pdf"}],
    }
    create_res = client.post("/api/v1/jobs", json=create_payload)
    job_id = uuid.UUID(create_res.json()["jobId"])

    conflict_res = client.get(f"/api/v1/jobs/{job_id}/result")
    assert conflict_res.status_code == 409
    assert conflict_res.json()["code"] == "CONFLICT"

    # 3. Succeeded job -> 200 with JobResultResponse
    output_file_id = uuid.uuid4()
    succeeded_job = JobResponse(
        jobId=job_id,
        toolId="rotate-pdf",
        status=JobStatus.SUCCEEDED,
        progressPercent=100,
        createdAt=datetime.now(timezone.utc),
        completedAt=datetime.now(timezone.utc),
        result=JobResult(
            outputFileId=output_file_id,
            filename="rotated_page.pdf",
            sizeBytes=2048,
            downloadUrl=f"/api/v1/jobs/{job_id}/result",
            mimeType="application/pdf",
        ),
    )
    _job_store[job_id] = succeeded_job

    success_res = client.get(f"/api/v1/jobs/{job_id}/result")
    assert success_res.status_code == 200
    result_data = success_res.json()
    assert result_data["jobId"] == str(job_id)
    assert result_data["status"] == "succeeded"
    assert result_data["result"]["outputFileId"] == str(output_file_id)
    assert result_data["result"]["downloadUrl"] == f"/api/v1/jobs/{job_id}/result"


def test_get_nonexistent_job_returns_404(client: TestClient) -> None:
    random_id = str(uuid.uuid4())
    response = client.get(f"/api/v1/jobs/{random_id}")
    assert response.status_code == 404
    data = response.json()
    assert data["code"] == "RESOURCE_NOT_FOUND"
    assert "message" in data
