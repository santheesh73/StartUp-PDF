"""Pre-Phase 15 Tests: 6 Backend Handlers, Persistence, Workers, Auth, Rate Limit, AI."""

import time
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.rate_limiter import RateLimiter
from app.db.database import DatabaseManager
from app.db.job_repository import JobRepository
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.intelligence.ai_provider import BaseAiProvider
from app.schemas.job import JobFileDescriptor, JobRequest
from app.services.job_service import JobService
from app.storage.local_storage import LocalStorage
from app.worker import Worker
from tests.fixtures.reading import text_of
from tests.fixtures.sample_pdfs import SamplePdfFixtures


def _upload_pdf(
    client: TestClient,
    filename: str = "doc.pdf",
    pages: int = 2,
    headers: dict[str, str] | None = None,
) -> str:
    pdf_bytes = SamplePdfFixtures.create_multi_page_pdf(pages)
    res = client.post(
        "/api/v1/files/upload",
        files={"file": (filename, pdf_bytes, "application/pdf")},
        headers=headers or {},
    )
    assert res.status_code == 201, res.text
    return str(res.json()["fileId"])


def _run_job(
    client: TestClient,
    tool_id: str,
    file_ids: list[str],
    parameters: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[str, bytes]:
    res = client.post(
        "/api/v1/jobs",
        json={
            "toolId": tool_id,
            "files": [{"fileId": fid, "filename": "input.pdf"} for fid in file_ids],
            "parameters": parameters or {},
        },
        headers=headers or {},
    )
    assert res.status_code == 202, res.text
    job_id = str(res.json()["jobId"])
    for _ in range(600):
        st = client.get(f"/api/v1/jobs/{job_id}", headers=headers or {})
        assert st.status_code == 200
        status_val = st.json()["status"]
        if status_val in ("succeeded", "completed"):
            break
        if status_val in ("failed", "cancelled", "expired"):
            raise AssertionError(f"Job {tool_id} failed: {st.json()}")
        time.sleep(0.05)
    else:
        raise AssertionError(f"Job {tool_id} timed out")

    dl = client.get(f"/api/v1/jobs/{job_id}/download", headers=headers or {})
    assert dl.status_code == 200
    return job_id, dl.content


# ------------------------------------------------------------------------------
# 1. Six Missing Backend Handlers E2E Tests
# ------------------------------------------------------------------------------


def test_six_backend_handlers_e2e(client: TestClient) -> None:
    eng = StandardPdfEngine()
    f1 = _upload_pdf(client, "a.pdf", pages=2)
    f2 = _upload_pdf(client, "b.pdf", pages=3)

    # 1. merge-pdf (2 + 3 = 5 pages)
    _, merged = _run_job(client, "merge-pdf", [f1, f2])
    assert merged.startswith(b"%PDF-")
    assert eng.inspect_pdf(merged)["pageCount"] == 5

    # 2. split-pdf (pages 1-2 from 3-page doc -> 2 pages)
    _, split_out = _run_job(client, "split-pdf", [f2], {"ranges": "1-2"})
    assert eng.inspect_pdf(split_out)["pageCount"] == 2

    # 3. page-numbers
    _, numbered = _run_job(client, "page-numbers", [f1], {"position": "bottom-center"})
    assert eng.inspect_pdf(numbered)["pageCount"] == 2
    assert "Page 1 of 2" in text_of(numbered)

    # 4. watermark
    _, watermarked = _run_job(
        client, "watermark", [f1], {"text": "CONFIDENTIAL", "opacity": 0.4, "rotation": 45}
    )
    assert eng.inspect_pdf(watermarked)["pageCount"] == 2
    assert text_of(watermarked).count("CONFIDENTIAL") == 2

    # 5. crop-pdf
    _, cropped = _run_job(client, "crop-pdf", [f1], {"margins": {"top": 20, "left": 20}})
    assert eng.inspect_pdf(cropped)["pageCount"] == 2
    assert b"/CropBox" in cropped

    # 6. pdf-to-jpg (returns valid JPEG magic bytes)
    _, jpg_out = _run_job(client, "pdf-to-jpg", [f1], {"page": 1, "dpi": 100})
    assert jpg_out[:3] == b"\xff\xd8\xff"


# ------------------------------------------------------------------------------
# 2. Database Persistence, Reversible Migrations & Multi-Worker Claiming
# ------------------------------------------------------------------------------


def test_db_migrations_persistence_and_multi_worker_claiming(tmp_path: Path) -> None:
    db_file = tmp_path / "test_jobs.db"
    db = DatabaseManager(db_path=db_file)
    db.migrate_down_v1()
    db.migrate_up()

    storage = LocalStorage(base_dir=tmp_path / "storage")
    repo = JobRepository(db=db)
    svc_a = JobService(storage=storage, engine=StandardPdfEngine(), repository=repo)

    fid = uuid4()
    storage.save_upload(fid, "persist.pdf", SamplePdfFixtures.create_multi_page_pdf(2))
    req = JobRequest(
        toolId="rotate-pdf",
        files=[JobFileDescriptor(fileId=fid, filename="persist.pdf")],
        parameters={"angle": 90},
    )
    created = svc_a.create_job(req)

    # Simulate process restart with brand-new JobService instance B
    svc_b = JobService(storage=storage, engine=StandardPdfEngine(), repository=repo)
    loaded = svc_b.get_job(created.jobId)
    assert loaded.jobId == created.jobId
    assert loaded.status.value == "queued"

    # Of two competing workers only one gets the job
    first, second = Worker(storage, repo), Worker(storage, repo)
    claim = first.repo.claim(first.id)
    assert claim is not None
    assert second.repo.claim(second.id) is None
    first.process(claim)
    done = svc_b.get_job(created.jobId)
    assert done.status.value == "succeeded"


# ------------------------------------------------------------------------------
# 3. Authentication, Session Revocation & Multi-Tenant Ownership Isolation
# ------------------------------------------------------------------------------


def test_auth_lifecycle_and_multi_tenant_isolation(client: TestClient) -> None:
    # Register & login User A and User B
    u_a = f"usera_{uuid4().hex[:6]}@example.com"
    u_b = f"userb_{uuid4().hex[:6]}@example.com"
    reg_a = client.post("/api/v1/auth/register", json={"email": u_a, "password": "Password123!"})
    reg_b = client.post("/api/v1/auth/register", json={"email": u_b, "password": "Password123!"})
    assert reg_a.status_code == 201
    assert reg_b.status_code == 201

    login_a = client.post("/api/v1/auth/login", json={"email": u_a, "password": "Password123!"})
    assert login_a.status_code == 200
    tok_a = login_a.json()["accessToken"]
    ref_a = login_a.cookies["refresh_token"]
    hdr_a = {"Authorization": f"Bearer {tok_a}"}

    login_b = client.post("/api/v1/auth/login", json={"email": u_b, "password": "Password123!"})
    tok_b = login_b.json()["accessToken"]
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    # User A uploads and processes a job
    fid_a = _upload_pdf(client, "secret_a.pdf", pages=1, headers=hdr_a)
    job_a, _ = _run_job(client, "rotate-pdf", [fid_a], {"angle": 90}, headers=hdr_a)

    # Cross-user access by User B and anonymous caller MUST fail with 403
    assert client.get(f"/api/v1/jobs/{job_a}", headers=hdr_b).status_code == 403
    assert client.get(f"/api/v1/jobs/{job_a}/download", headers=hdr_b).status_code == 403
    assert client.post(f"/api/v1/jobs/{job_a}/cancel", headers=hdr_b).status_code == 403
    assert client.get(f"/api/v1/jobs/{job_a}").status_code == 403

    # Refresh token rotation
    ref_res = client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"refresh_token={ref_a}", "Origin": settings.CORS_ORIGINS[0]},
    )
    assert ref_res.status_code == 200
    new_tok_a = ref_res.json()["accessToken"]
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_tok_a}"})
    assert me_res.status_code == 200

    # Logout revokes current token
    out_res = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {new_tok_a}"})
    assert out_res.status_code == 200
    after_out = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_tok_a}"})
    assert after_out.status_code == 401


# ------------------------------------------------------------------------------
# 4. Shared SQLite Rate Limiter Tests
# ------------------------------------------------------------------------------


def test_rate_limiter_enforces_limit_across_instances(tmp_path: Path) -> None:
    db = DatabaseManager(db_path=tmp_path / "rl.db")
    rl_worker1 = RateLimiter(db=db)
    rl_worker2 = RateLimiter(db=db)

    rl_worker1.check("jobs:user1", limit=2, window_seconds=60)
    rl_worker2.check("jobs:user1", limit=2, window_seconds=60)
    try:
        rl_worker1.check("jobs:user1", limit=2, window_seconds=60)
        raise AssertionError("Expected HTTPException 429")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 429


# ------------------------------------------------------------------------------
# 5. AI Summarizer & Translate PDF Provider Abstraction Tests
# ------------------------------------------------------------------------------


class _MockAiProvider(BaseAiProvider):
    @property
    def provider_name(self) -> str:
        return "mock-test-provider"

    async def summarize(self, text: str, max_words: int = 250) -> str:
        return f"Summary ({len(text)} chars)"

    async def translate(self, text: str, target_language: str) -> str:
        return f"[{target_language}] {text[:40]}"


def test_ai_endpoints_consent_and_unavailable_handling(client: TestClient) -> None:
    text_pdf = (
        b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
        b"/Contents 4 0 R >>\nendobj\n"
        b"4 0 obj\n<< /Length 48 >>\nstream\n"
        b"BT /F1 12 Tf 72 720 Td (Quarterly audit report.) Tj ET\nendstream\nendobj\n"
        b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n250\n%%EOF\n"
    )
    up = client.post(
        "/api/v1/files/upload",
        files={"file": ("ai_doc.pdf", text_pdf, "application/pdf")},
    )
    assert up.status_code == 201
    fid = str(up.json()["fileId"])

    # Without API credentials -> honest 503 AI_PROVIDER_UNAVAILABLE
    res_unavail = client.post(
        "/api/v1/ai/summarize",
        json={"fileId": fid, "userConsent": True},
    )
    assert res_unavail.status_code == 503
    assert res_unavail.json()["code"] == "AI_PROVIDER_UNAVAILABLE"

    # With mock provider double -> enforces explicit userConsent=True
    with patch("app.api.v1.endpoints.ai._get_provider_dep", return_value=_MockAiProvider()):
        no_consent = client.post(
            "/api/v1/ai/summarize",
            json={"fileId": fid, "userConsent": False},
        )
        assert no_consent.status_code == 400
        assert no_consent.json()["code"] == "CONSENT_REQUIRED"

        ok_sum = client.post(
            "/api/v1/ai/summarize",
            json={"fileId": fid, "userConsent": True},
        )
        assert ok_sum.status_code == 200
        assert "Summary" in ok_sum.json()["summary"]

        ok_tr = client.post(
            "/api/v1/ai/translate",
            json={"fileId": fid, "userConsent": True, "targetLanguage": "Spanish"},
        )
        assert ok_tr.status_code == 200
        assert ok_tr.json()["targetLanguage"] == "Spanish"
