import uuid
from fastapi.testclient import TestClient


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

    response = client.post("/api/v1/jobs", json=payload)
    assert response.status_code == 202

    data = response.json()
    assert "jobId" in data
    assert data["toolId"] == "merge-pdf"
    assert data["status"] == "pending"
    assert data["progressPercent"] == 0
    assert "createdAt" in data

    # Verify that engine under evaluation error note is present
    assert data["error"]["code"] == "ENGINE_UNDER_EVALUATION"


def test_create_job_missing_files_validation_error(client: TestClient) -> None:
    payload = {
        "toolId": "merge-pdf",
        "parameters": {},
        "files": [],
    }

    response = client.post("/api/v1/jobs", json=payload)
    assert response.status_code == 422


def test_get_job_workflow(client: TestClient) -> None:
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

    # 3. Cancel the job
    cancel_res = client.post(f"/api/v1/jobs/{job_id}/cancel")
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"
    assert cancel_res.json()["completedAt"] is not None


def test_get_nonexistent_job_returns_404(client: TestClient) -> None:
    random_id = str(uuid.uuid4())
    response = client.get(f"/api/v1/jobs/{random_id}")
    assert response.status_code == 404
    data = response.json()
    assert data["error"] == "HTTP_EXCEPTION"
