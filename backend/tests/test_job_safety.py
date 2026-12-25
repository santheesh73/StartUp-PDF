"""Phase 3: one executor, isolation, secrets, clean-up, limits and safe downloads."""

import json
import logging
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from app.api.deps import get_job_repository, get_storage
from app.core import secrets
from app.core.config import Settings, settings
from app.core.http import client_address, content_disposition
from app.db import database
from app.db.database import DatabaseManager
from app.engines.intelligence.ai_provider import OpenAiCompatibleAiProvider
from app.engines.isolation import run_isolated
from app.engines.pdf.document import ToolError
from app.main import app
from app.worker import Worker
from tests.fixtures.real import FILES, real

BACKEND = Path(__file__).resolve().parents[1]
REPORT = real("report.pdf").read_bytes()
Json = dict[str, Any]


def upload(
    client: Any, data: bytes = REPORT, name: str = "report.pdf", **options: Any
) -> httpx.Response:
    return client.post(  # type: ignore[no-any-return]
        "/api/v1/files/upload", files={"file": (name, data, "application/pdf")}, **options
    )


def start(
    client: Any, tool: str, parameters: Json, data: bytes = REPORT, name: str = "report.pdf"
) -> str:
    file_id = upload(client, data, name).json()["fileId"]
    response = client.post("/api/v1/jobs", json={
        "toolId": tool, "parameters": parameters,
        "files": [{"fileId": file_id, "filename": name}],
    })
    assert response.status_code == 202, response.text
    return str(response.json()["jobId"])


def wait_for(check: Callable[[], Any], seconds: float = 40) -> Any:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        found = check()
        if found:
            return found
        time.sleep(0.05)
    raise AssertionError("Nothing happened in time")


def ended(client: Any, job_id: str) -> Json:
    def check() -> Json | None:
        job: Json = client.get(f"/api/v1/jobs/{job_id}").json()
        return job if job["status"] not in ("queued", "processing") else None

    return wait_for(check)  # type: ignore[no-any-return]


# One executor


@pytest.fixture
def server(tmp_path: Path, isolated_test_environment: None) -> Iterator[Any]:
    """The API and workers as real programs that share a folder."""
    started: list[subprocess.Popen[bytes]] = []
    env = {
        **os.environ, "STORAGE_DIR": settings.STORAGE_DIR, "DB_PATH": settings.DB_PATH,
        "ALLOW_UNVERIFIED_TOOLS": "true", "RATE_LIMIT_ENABLED": "false",
        "WORKER_HEARTBEAT_SECONDS": "0.3", "WORKER_LOST_SECONDS": "1.5",
        "CLEANUP_INTERVAL_SECONDS": "0.5", "JOB_MEMORY_LIMIT_MB": "600",
    }

    class Server:
        log = tmp_path / "log.txt"
        client: httpx.Client

        def run(self, *command: str) -> subprocess.Popen[bytes]:
            with open(self.log, "ab") as log:
                program = subprocess.Popen(
                    [sys.executable, "-m", *command], cwd=BACKEND, env=env, stdout=log, stderr=log
                )
            started.append(program)
            return program

        def worker(self) -> subprocess.Popen[bytes]:
            return self.run("app.worker")

    found = Server()
    port = 20000 + os.getpid() % 20000
    found.run("uvicorn", "app.main:app", "--port", str(port))
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30) as client:
        found.client = client

        def alive() -> bool:
            try:
                return client.get("/api/v1/health/live").status_code == 200
            except httpx.TransportError:
                return False

        try:
            wait_for(alive)
            yield found
        finally:
            for program in started:
                program.terminate()
            for program in started:
                program.wait(20)


def test_twenty_jobs_run_exactly_once_on_two_workers(server: Any) -> None:
    server.worker()
    server.worker()
    with ThreadPoolExecutor(20) as pool:
        jobs = list(pool.map(
            lambda _: start(server.client, "rotate-pdf", {"angle": 90}), range(20)
        ))
    assert {ended(server.client, job)["status"] for job in jobs} == {"succeeded"}
    log = server.log.read_text()
    assert [log.count(f"Job {job} (rotate-pdf) ended") for job in jobs] == [1] * 20
    outputs = list((Path(settings.STORAGE_DIR) / "outputs").glob("*.bin"))
    assert len(outputs) == 20


def test_killed_worker_is_replaced_by_one_that_started_before_the_upload(server: Any) -> None:
    first, second = server.worker(), server.worker()
    wait_for(lambda: server.log.read_text().count(" started") >= 2)
    scan = real("scan.pdf").read_bytes()
    job = start(server.client, "ocr-pdf", {"language": "eng"}, scan)
    repo = get_job_repository()

    def owner() -> str | None:
        with repo.db.connection() as conn:
            return conn.execute(  # type: ignore[no-any-return]
                "SELECT worker_id FROM jobs WHERE job_id = ? AND status = 'processing'", (job,)
            ).fetchone()

    row = wait_for(owner)
    killed = first if f"-{first.pid}-" in row[0] else second
    killed.send_signal(signal.SIGKILL)
    killed.wait()
    assert ended(server.client, job)["status"] == "succeeded"
    with repo.db.connection() as conn:
        found = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job,)).fetchone()
    assert found["retry_count"] == 1 and found["worker_id"] != row[0]


def test_hostile_files_do_not_stop_the_server(server: Any) -> None:
    """The first froze the old server for over a minute. The second unpacks to 600 MB.

    With the normal limit of 2 GB it is processed correctly (see the real-file matrix), so this
    server allows less.
    """
    server.worker()
    freeze, bomb = real("freeze.pdf").read_bytes(), real("bomb.pdf").read_bytes()
    slowest = 0.0
    done = threading.Event()

    def watch() -> None:
        nonlocal slowest
        while not done.is_set():
            begin = time.monotonic()
            assert httpx.get(f"{server.client.base_url}/api/v1/health/live").status_code == 200
            slowest = max(slowest, time.monotonic() - begin)
            time.sleep(0.02)

    with ThreadPoolExecutor(1) as pool:
        watching = pool.submit(watch)
        try:
            jobs = [
                start(server.client, "rotate-pdf", {"angle": 90}, freeze),
                start(server.client, "pdf-to-jpg", {"pages": "1"}, bomb),
            ]
            file_id = upload(server.client, freeze).json()["fileId"]
            direct = server.client.post("/api/v1/documents/inspect", json={"fileId": file_id})
            errors = [ended(server.client, job)["error"] for job in jobs]
        finally:
            done.set()
        watching.result()
    codes = [error["code"] if error else None for error in errors]
    assert codes[0] == "INVALID_PDF"
    assert codes[1] in ("OUT_OF_MEMORY", "PROCESSING_CRASHED")
    assert direct.status_code == 400
    assert slowest < 1


def test_expired_files_disappear_without_a_restart(server: Any) -> None:
    server.worker()
    job = start(server.client, "rotate-pdf", {"angle": 90})
    assert ended(server.client, job)["status"] == "succeeded"
    root = Path(settings.STORAGE_DIR)
    descriptions = [*root.glob("uploads/*.meta.json"), *root.glob("outputs/*.meta.json")]
    assert len(descriptions) == 2
    for path in descriptions:
        data = json.loads(path.read_text())
        data["expires_at"] = "2020-01-01T00:00:00+00:00"
        path.write_text(json.dumps(data))
    with get_job_repository().db.connection() as conn:
        conn.execute("UPDATE jobs SET expires_at = '2020-01-01T00:00:00+00:00'")
        conn.execute("UPDATE file_ownership SET expires_at = '2020-01-01T00:00:00+00:00'")
    wait_for(lambda: not [*root.glob("uploads/*"), *root.glob("outputs/*")])
    wait_for(lambda: server.client.get(f"/api/v1/jobs/{job}").status_code == 404)


def test_purge_removes_every_kind_of_expired_row() -> None:
    repo = get_job_repository()
    old = "2020-01-01T00:00:00+00:00"
    with repo.db.connection() as conn:
        conn.execute("INSERT INTO users VALUES ('u', 'a@example.com', 'x', ?)", (old,))
        conn.execute("INSERT INTO sessions VALUES ('s', 'u', 'x', ?, 0)", (old,))
        conn.execute("INSERT INTO rate_limits VALUES ('jobs:a', 3, 5)")
        conn.execute("INSERT INTO workers VALUES ('w', ?)", (old,))
        conn.execute(
            "INSERT INTO file_ownership (file_id, category, created_at) VALUES ('f', 'x', ?)",
            (old,),
        )
        conn.execute(
            "INSERT INTO jobs (job_id, tool_id, status, files_json, parameters_json, created_at, "
            "expires_at) VALUES ('j', 'x', 'queued', '[]', '{}', ?, ?)", (old, old),
        )
        conn.execute("INSERT INTO job_secrets VALUES ('j', x'00')")
    repo.purge()
    with repo.db.connection() as conn:
        for table in ("sessions", "rate_limits", "workers", "file_ownership", "jobs",
                      "job_secrets"):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1


# Isolation


def _sleep(marker: str) -> None:
    subprocess.Popen([sys.executable, "-c", f"import time; time.sleep(60)  # {marker}"])
    time.sleep(60)


def _allocate() -> int:
    return len(bytearray(8 << 30))


def _crash() -> None:
    os.kill(os.getpid(), signal.SIGSEGV)


def _leak() -> None:
    raise RuntimeError("secret text of the document")


def test_time_limit_stops_the_process_and_its_children() -> None:
    marker = uuid4().hex
    with pytest.raises(ToolError) as error:
        run_isolated(_sleep, marker, timeout=3)
    assert error.value.code == "PROCESSING_TIMEOUT"
    time.sleep(0.2)
    running = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
    assert marker not in running


def test_memory_limit_and_crashes_become_errors() -> None:
    with pytest.raises(ToolError) as error:
        run_isolated(_allocate)
    assert error.value.code == "OUT_OF_MEMORY"
    with pytest.raises(ToolError) as error:
        run_isolated(_crash)
    assert error.value.code == "PROCESSING_CRASHED"
    with pytest.raises(ToolError) as error:
        run_isolated(_leak)
    assert error.value.code == "PROCESSING_FAILED"
    assert "secret text" not in f"{error.value} {error.value.details}"


# Cancelling and final states


def test_cancel_stops_the_process_and_deletes_its_files(client: TestClient) -> None:
    data = real("scan.pdf").read_bytes()
    job = start(client, "ocr-pdf", {"language": "eng"}, data)
    wait_for(lambda: client.get(f"/api/v1/jobs/{job}").json()["status"] == "processing")
    assert client.post(f"/api/v1/jobs/{job}/cancel").json()["status"] == "cancelled"
    root = Path(settings.STORAGE_DIR)
    time.sleep(3)
    assert client.get(f"/api/v1/jobs/{job}").json()["status"] == "cancelled"
    assert not [*root.glob("outputs/*"), *root.glob("intermediates/*")]


def test_final_states_are_never_overwritten(client: TestClient, no_worker: None) -> None:
    repo = get_job_repository()
    job = start(client, "rotate-pdf", {"angle": 90})
    worker = Worker()
    claim = repo.claim(worker.id)
    assert claim is not None
    client.post(f"/api/v1/jobs/{job}/cancel")
    worker.process(claim)  # Ends without a result
    assert client.get(f"/api/v1/jobs/{job}").json()["status"] == "cancelled"

    job = start(client, "rotate-pdf", {"angle": 90})
    worker.process(repo.claim(worker.id))  # type: ignore[arg-type]
    assert client.post(f"/api/v1/jobs/{job}/cancel").json()["status"] == "succeeded"


def test_job_fails_after_the_last_retry(
    client: TestClient, no_worker: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "WORKER_LOST_SECONDS", -1)
    job = start(client, "rotate-pdf", {"angle": 90})
    repo = get_job_repository()
    claims = [repo.claim(f"worker-{i}") for i in range(4)]
    assert [c.attempt if c else None for c in claims] == [0, 1, 2, None]
    assert ended(client, job)["error"]["code"] == "WORKER_LOST"
    assert claims[0] is not None and not repo.still_claimed(claims[0])


# Secrets


def _everything_stored() -> bytes:
    root = Path(settings.STORAGE_DIR)
    return b"".join(p.read_bytes() for p in root.rglob("*") if p.is_file())


def test_password_is_stored_nowhere(server: Any) -> None:
    password = f"Pass-{uuid4().hex}"
    job = start(server.client, "protect-pdf", {"password": password})
    assert password.encode() not in _everything_stored()  # Not even while the job waits
    repo = get_job_repository()
    with repo.db.connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM job_secrets").fetchone()[0] == 1
    server.worker()
    assert ended(server.client, job)["status"] == "succeeded"
    wrong = start(server.client, "unlock-pdf", {"password": password},
                  real("encrypted_aes256.pdf").read_bytes())
    failed = ended(server.client, wrong)
    assert failed["error"]["code"] == "WRONG_PASSWORD" and password not in json.dumps(failed)
    with repo.db.connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM job_secrets").fetchone()[0] == 0
    assert password.encode() not in _everything_stored()
    assert password not in server.log.read_text()


def test_parameters_are_bound_to_their_job() -> None:
    data = secrets.encrypt("job-1", {"password": "x"})
    assert secrets.decrypt("job-1", data) == {"password": "x"}
    with pytest.raises(secrets.SecretsUnavailable):
        secrets.decrypt("job-2", data)


def test_migration_removes_stored_secrets(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at)")
        database._first(conn)
        conn.execute("INSERT INTO schema_migrations VALUES (1, 'x')")
        for status in ("succeeded", "queued"):
            conn.execute(
                "INSERT INTO jobs (job_id, tool_id, status, files_json, parameters_json, "
                "idempotency_key, created_at, expires_at) "
                "VALUES (?, 'protect-pdf', ?, '[]', ?, 'same', 'x', 'x')",
                (status, status, '{"password": "old-plain-password"}'),
            )
    conn.close()
    assert b"old-plain-password" in path.read_bytes()
    with DatabaseManager(path).connection() as conn:
        rows = {r["job_id"]: r for r in conn.execute("SELECT * FROM jobs")}
    assert rows["succeeded"]["status"] == "succeeded"
    assert json.loads(rows["queued"]["error_json"])["code"] == "JOB_INTERRUPTED"
    for file in tmp_path.glob("old.db*"):
        assert b"old-plain-password" not in file.read_bytes()


def test_no_filenames_in_logs(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    logging.getLogger("startup_pdf").propagate = True
    with caplog.at_level(logging.DEBUG):
        job = start(client, "rotate-pdf", {"angle": 90}, name="private-diagnosis.pdf")
        ended(client, job)
        client.get(f"/api/v1/jobs/{job}/download")
    ours = [r.getMessage() for r in caplog.records if r.name.startswith("startup_pdf")]
    assert ours and not any("private-diagnosis" in m for m in ours)


# Uploads


def test_uploads_are_rate_limited(client: TestClient, no_worker: None) -> None:
    codes = [upload(client).status_code for _ in range(settings.RATE_LIMIT_UPLOADS_PER_MIN + 5)]
    assert codes.count(201) <= settings.RATE_LIMIT_UPLOADS_PER_MIN
    assert codes[-1] == 429


def test_large_upload_is_refused_before_it_has_arrived(
    client: TestClient, no_worker: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_BYTES", 1 << 20)
    sent = 0

    def body() -> Iterator[bytes]:
        nonlocal sent
        yield (b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\n\r\n'
               b"%PDF-1.7\n")
        while sent < 50 << 20:
            sent += 1 << 16
            yield b" " * (1 << 16)

    response = client.post(  # Without a length, so only counting helps
        "/api/v1/files/upload", content=body(),
        headers={"Content-Type": "multipart/form-data; boundary=x"},
    )
    assert response.status_code == 413
    assert response.json()["code"] == "FILE_TOO_LARGE"
    assert upload(client, REPORT + b" " * (2 << 20)).status_code == 413
    assert not list((Path(settings.STORAGE_DIR) / "uploads").iterdir())


def test_storage_limit_per_user(
    client: TestClient, no_worker: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "MAX_STORAGE_PER_USER_BYTES", int(len(REPORT) * 2.5))
    assert [upload(client).status_code for _ in range(3)] == [201, 201, 413]
    client.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "Pass1234!"})
    login = client.post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": "Pass1234!"}
    ).json()
    headers = {"Authorization": f"Bearer {login['accessToken']}"}
    assert upload(client, headers=headers).status_code == 201


def test_damaged_files_can_be_uploaded_for_repair(client: TestClient) -> None:
    job = start(client, "repair-pdf", {}, real("truncated.pdf").read_bytes())
    assert ended(client, job)["status"] == "succeeded"


@pytest.mark.parametrize("name", ["a.docx", "a.png", "a.jpg", "a.webp", "a.bmp"])
def test_wrong_content_is_refused(client: TestClient, no_worker: None, name: str) -> None:
    response = upload(client, REPORT, name)
    assert (response.status_code, response.json()["code"]) == (400, "INVALID_FORMAT")


# Idempotency


def _submit(client: TestClient, file_id: str, key: str, angle: int = 90, **more: Any) -> Any:
    return client.post("/api/v1/jobs", json={
        "toolId": "rotate-pdf", "parameters": {"angle": angle},
        "files": [{"fileId": file_id, "filename": "a.pdf"}],
    }, headers={"Idempotency-Key": key}, **more)


def test_idempotency(client: TestClient, no_worker: None) -> None:
    mine, other = (upload(client).json()["fileId"] for _ in range(2))
    first = _submit(client, mine, "key-1").json()["jobId"]
    assert _submit(client, mine, "key-1").json()["jobId"] == first
    conflict = _submit(client, mine, "key-1", 180)
    assert (conflict.status_code, conflict.json()["code"]) == (409, "IDEMPOTENCY_CONFLICT")
    # Another caller without an account has other files, and never gets this job
    assert _submit(client, other, "key-1").json()["jobId"] != first
    with ThreadPoolExecutor(8) as pool:
        same = {r.json()["jobId"] for r in pool.map(
            lambda _: _submit(client, mine, "key-2"), range(8)
        )}
    assert len(same) == 1


def test_database_refuses_a_second_job_with_the_same_key(
    client: TestClient, no_worker: None
) -> None:
    first = _submit(client, upload(client).json()["fileId"], "key").json()["jobId"]
    with get_job_repository().db.connection() as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO jobs (job_id, tool_id, status, files_json, parameters_json, created_at, "
            "expires_at, idempotency_scope, idempotency_key) SELECT 'copy', tool_id, status, "
            "files_json, parameters_json, created_at, expires_at, idempotency_scope, "
            "idempotency_key FROM jobs WHERE job_id = ?", (first,),
        )


# Downloads


def test_tamil_filename(client: TestClient) -> None:
    name = "தமிழ் ஆவணம்.pdf"
    job = start(client, "rotate-pdf", {"angle": 90}, (FILES / name).read_bytes(), name)
    result = ended(client, job)["result"]
    for url in (f"/api/v1/jobs/{job}/download",
                f"/api/v1/files/{result['outputFileId']}/download"):
        response = client.get(url)
        assert response.status_code == 200
        header = response.headers["content-disposition"]
        assert header.isascii() and "filename*=UTF-8''%E0%AE%A4" in header
        assert response.content.startswith(b"%PDF-")


@pytest.mark.parametrize(("name", "plain"), [
    ('a"; evil="x.pdf', "a_ evil_x.pdf"),
    ("a\r\nSet-Cookie: x=1.pdf", "aSet-Cookie_ x_1.pdf"),
    ("résumé.pdf", "resume.pdf"),
    ("தமிழ்.pdf", "document.pdf"),
    ("", "document.pdf"),
    ("invoice\u202efdp.exe", "invoicefdp.exe"),
])
def test_download_header_cannot_be_broken(name: str, plain: str) -> None:
    header = content_disposition(name)
    assert header.startswith(f'attachment; filename="{plain}"; filename*=UTF-8\'\'')
    assert header.count('"') == 2 and "\r" not in header and "\n" not in header


def test_downloads_have_the_right_type(client: TestClient) -> None:
    job = start(client, "pdf-to-jpg", {"pages": "1-2"})
    ended(client, job)
    response = client.get(f"/api/v1/jobs/{job}/download")
    assert response.headers["content-type"] == "application/zip"
    assert ".zip" in response.headers["content-disposition"]


# Addresses


def _request(peer: str, forwarded: str) -> Request:
    return Request({
        "type": "http", "client": (peer, 1), "headers": [(b"x-forwarded-for", forwarded.encode())],
    })


def test_client_address(monkeypatch: pytest.MonkeyPatch) -> None:
    assert client_address(_request("10.0.0.5", "1.1.1.1")) == "10.0.0.5"  # Nobody is trusted
    monkeypatch.setattr(settings, "TRUSTED_PROXIES", ["10.0.0.0/8"])
    assert client_address(_request("10.0.0.5", "1.1.1.1")) == "1.1.1.1"
    # A caller can put anything in front, but not after what the proxy saw
    assert client_address(_request("10.0.0.5", "9.9.9.9, 1.1.1.1, 10.0.0.7")) == "1.1.1.1"
    assert client_address(_request("8.8.8.8", "1.1.1.1")) == "8.8.8.8"
    assert client_address(_request("10.0.0.5", "nonsense")) == "10.0.0.5"


# AI errors


@pytest.mark.parametrize(("answer", "status", "code"), [
    (httpx.ReadTimeout("slow"), 504, "AI_PROVIDER_TIMEOUT"),
    (httpx.ConnectError("down"), 502, "AI_PROVIDER_ERROR"),
    (httpx.Response(429), 503, "AI_PROVIDER_BUSY"),
    (httpx.Response(500, text="secret text"), 502, "AI_PROVIDER_ERROR"),
    (httpx.Response(401), 502, "AI_PROVIDER_ERROR"),
    (httpx.Response(200, text="not json"), 502, "AI_PROVIDER_ERROR"),
    (httpx.Response(200, json={"choices": []}), 502, "AI_PROVIDER_ERROR"),
])
def test_ai_provider_errors(
    monkeypatch: pytest.MonkeyPatch, answer: Any, status: int, code: str
) -> None:
    async def post(self: Any, url: str, **_: Any) -> httpx.Response:
        if isinstance(answer, Exception):
            raise answer
        return answer  # type: ignore[no-any-return]

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setattr(
        "app.api.v1.endpoints.ai._get_provider_dep",
        lambda: OpenAiCompatibleAiProvider("key", "model", "https://ai.example.com/v1"),
    )
    client = TestClient(app)
    file_id = upload(client).json()["fileId"]
    response = client.post("/api/v1/ai/summarize", json={"fileId": file_id, "userConsent": True})
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert "secret text" not in response.text


# Production settings


@pytest.mark.parametrize(("change", "name"), [
    ({"AUTH_SECRET_KEY": ""}, "AUTH_SECRET_KEY"),
    ({"JOB_SECRETS_KEY": ""}, "JOB_SECRETS_KEY"),
    ({"JOB_SECRETS_KEY": "a" * 40}, "JOB_SECRETS_KEY"),
    ({"JOB_SECRETS_KEY": "kX9-vQ2_mB7-tR4_wZ8-pL5_hN3-dF6_"}, "different"),
    ({"AUTH_REQUIRED": False}, "AUTH_REQUIRED"),
])
def test_production_refuses_weak_settings(change: Json, name: str) -> None:
    good: Json = {
        "ENVIRONMENT": "production", "AUTH_SECRET_KEY": "kX9-vQ2_mB7-tR4_wZ8-pL5_hN3-dF6_",
        "JOB_SECRETS_KEY": "aJ4_rT8-cV1_yG6-nS9_eK2-uM7_bH5-", "AUTH_REQUIRED": True,
        "_env_file": None,
    }
    Settings(**good)
    with pytest.raises(ValueError, match=name):
        Settings(**{**good, **change})


def test_worker_reads_files_uploaded_later() -> None:
    """The old worker listed the files once, when it started."""
    from app.storage.local_storage import LocalStorage

    before = LocalStorage()
    file_id: UUID = get_storage().save_upload(uuid4(), "a.pdf", REPORT).file_id
    assert before.read_bytes(file_id) == REPORT
