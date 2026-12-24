"""Phase 7: readiness tells the truth, and metrics hold no personal data."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_job_repository
from app.core.config import settings
from app.worker import Worker
from tests.test_job_safety import ended, start, upload

READY = "/api/v1/health/ready"
TOKEN = "monitoring-token-for-tests-0123456789"


def failed_checks(client: TestClient) -> list[str]:
    response = client.get(READY)
    assert response.status_code == 503
    error = response.json()
    details = error.get("details") or error["detail"]["details"]
    return [name for name, ok in details.items() if not ok]


def test_not_ready_without_a_worker(no_worker: None, client: TestClient) -> None:
    assert failed_checks(client) == ["workerRunning"]
    repo = get_job_repository()
    repo.heartbeat("w1")
    assert client.get(READY).status_code == 200
    with repo.db.connection() as conn:
        conn.execute("UPDATE workers SET last_seen = '2020-01-01T00:00:00.000000+00:00'")
    assert failed_checks(client) == ["workerRunning"]


def test_a_stopped_worker_signs_off(no_worker: None, client: TestClient) -> None:
    worker = Worker()
    worker.repo.heartbeat(worker.id)
    worker.stopping.set()
    worker.run()
    assert failed_checks(client) == ["workerRunning"]


def test_not_ready_without_the_database(client: TestClient, no_worker: None) -> None:
    get_job_repository().heartbeat("w1")
    assert client.get(READY).status_code == 200
    database = Path(settings.DB_PATH)
    for path in database.parent.glob(f"{database.name}*"):
        path.unlink()
    database.write_bytes(b"This is not a database. " * 50)
    assert set(failed_checks(client)) == {"databaseAvailable", "workerRunning"}
    assert client.get("/api/v1/health/live").status_code == 200


def test_not_ready_without_storage(
    client: TestClient, no_worker: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    get_job_repository().heartbeat("w1")
    (tmp_path / "file").write_text("in the way")
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path / "file"))
    assert failed_checks(client) == ["storageWritable"]


def test_metrics_need_the_token(
    client: TestClient, no_worker: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    for sent in ("", "Bearer ", "Bearer wrong"):
        assert client.get("/api/v1/metrics", headers={"Authorization": sent}).status_code == 404
    monkeypatch.setattr(settings, "METRICS_TOKEN", TOKEN)
    for sent in ("", "Bearer ", "Bearer wrong"):
        assert client.get("/api/v1/metrics", headers={"Authorization": sent}).status_code == 404


def test_metrics_count_jobs_without_personal_data(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "METRICS_TOKEN", TOKEN)
    good = start(client, "rotate-pdf", {"rotation": 90}, name="salary-of-asha.pdf")
    bad = start(client, "redact-pdf", {"targetText": "secret-word-xyz"})
    assert ended(client, good)["status"] == "succeeded"
    assert ended(client, bad)["error"]["code"] == "NO_MATCHES_FOUND"
    response = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {TOKEN}"})
    text = response.text
    assert response.status_code == 200
    assert 'startup_pdf_jobs_total{tool="rotate-pdf",outcome="succeeded"} 1\n' in text
    assert 'startup_pdf_jobs_total{tool="redact-pdf",outcome="NO_MATCHES_FOUND"} 1\n' in text
    values = dict(line.rsplit(" ", 1) for line in text.splitlines() if not line.startswith("#"))
    assert values["startup_pdf_jobs_queued"] == "0"
    assert values["startup_pdf_workers_running"] == "1"
    assert float(values["startup_pdf_stored_bytes"]) > 1000
    assert float(values["startup_pdf_worker_last_heartbeat_timestamp_seconds"]) > 1e9
    assert float(
        values['startup_pdf_job_seconds_total{tool="rotate-pdf",outcome="succeeded"}']
    ) > 0
    for private in ("salary", "asha", "secret-word", good, bad):
        assert private not in text


def test_totals_survive_the_jobs(client: TestClient, no_worker: None) -> None:
    repo = get_job_repository()
    file_id = upload(client).json()["fileId"]
    job = client.post("/api/v1/jobs", json={
        "toolId": "rotate-pdf", "parameters": {"rotation": 90},
        "files": [{"fileId": file_id, "filename": "a.pdf"}],
    }).json()["jobId"]
    assert repo.totals()["queued"] == 1
    client.post(f"/api/v1/jobs/{job}/cancel")
    with repo.db.connection() as conn:
        conn.execute("UPDATE jobs SET expires_at = '2020'")
    repo.purge()
    assert repo.totals()["queued"] == 0
    assert repo.totals()["ended"] == [("rotate-pdf", "cancelled", 1, 0.0)]
