"""Final Pre-Phase 15 Audit Remediation Tests (AUD-01, AUD-02, AUD-05)."""

import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_job_repository
from app.core.config import Settings, settings
from tests.fixtures.sample_pdfs import SamplePdfFixtures


def _register_and_login(client: TestClient, tag: str) -> dict[str, str]:
    email = f"{tag}_{uuid4().hex[:6]}@example.com"
    pw = "StrongPassword123!"
    reg = client.post("/api/v1/auth/register", json={"email": email, "password": pw})
    assert reg.status_code == 201
    res = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['accessToken']}"}


def _upload_for(client: TestClient, headers: dict[str, str]) -> str:
    pdf_bytes = SamplePdfFixtures.create_multi_page_pdf(1)
    res = client.post(
        "/api/v1/files/upload",
        files={"file": ("owned.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert res.status_code == 201
    return str(res.json()["fileId"])


def test_aud01_endpoint_ownership_and_generated_output_isolation(client: TestClient) -> None:
    hdr_a = _register_and_login(client, "own_a")
    hdr_b = _register_and_login(client, "own_b")
    fid_a = _upload_for(client, hdr_a)
    fid_b = _upload_for(client, hdr_b)

    # User A can inspect, compress, and download their own outputs
    ok_insp = client.post("/api/v1/documents/inspect", json={"fileId": fid_a}, headers=hdr_a)
    assert ok_insp.status_code == 200
    comp_a = client.post("/api/v1/optimization/compress", json={"fileId": fid_a}, headers=hdr_a)
    assert comp_a.status_code == 200
    comp_out_id = comp_a.json()["outputFileId"]
    assert client.get(f"/api/v1/files/{comp_out_id}/download", headers=hdr_a).status_code == 200

    # User B MUST receive 403 on all direct routers for User A's input & generated output
    protected_posts = [
        ("/api/v1/documents/inspect", {"fileId": fid_a}),
        ("/api/v1/documents/validate", {"fileId": fid_a}),
        ("/api/v1/documents/forms/inspect", {"fileId": fid_a}),
        ("/api/v1/documents/security/inspect", {"fileId": fid_a}),
        ("/api/v1/signatures/verify", {"fileId": fid_a}),
        ("/api/v1/optimization/analyze", {"fileId": fid_a}),
        ("/api/v1/optimization/compress", {"fileId": fid_a}),
        ("/api/v1/documents/compare", {"doc1FileId": fid_a, "doc2FileId": fid_b}),
    ]
    for path, body in protected_posts:
        assert client.post(path, json=body, headers=hdr_b).status_code == 403, path

    assert client.get(f"/api/v1/files/{comp_out_id}/download", headers=hdr_b).status_code == 403
    assert client.get(f"/api/v1/files/{comp_out_id}/download").status_code == 403


def test_aud01_auth_required_and_revoked_token_and_rate_limit(client: TestClient) -> None:
    hdr_a = _register_and_login(client, "strict")
    fid_a = _upload_for(client, hdr_a)

    orig_auth_req = settings.AUTH_REQUIRED
    try:
        settings.AUTH_REQUIRED = True
        # Health endpoints remain intentionally public
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/health/live").status_code == 200
        assert client.get("/api/v1/health/ready").status_code == 200

        # Unauthenticated access rejected with 401
        unauth = client.post("/api/v1/optimization/analyze", json={"fileId": fid_a})
        assert unauth.status_code == 401
        assert client.post("/api/v1/documents/inspect", json={"fileId": fid_a}).status_code == 401

        # Logout revokes token -> 401
        assert client.post("/api/v1/auth/logout", headers=hdr_a).status_code == 200
        revoked = client.post("/api/v1/optimization/analyze", json={"fileId": fid_a}, headers=hdr_a)
        assert revoked.status_code == 401
    finally:
        settings.AUTH_REQUIRED = orig_auth_req

    # Rate limit enforcement on direct processing router
    hdr_rl = _register_and_login(client, "rl")
    fid_rl = _upload_for(client, hdr_rl)
    orig_limit = settings.RATE_LIMIT_JOBS_PER_MIN
    try:
        settings.RATE_LIMIT_JOBS_PER_MIN = 2
        if time.time() % 60 > 50:  # The limit counts per clock minute
            time.sleep(61 - time.time() % 60)
        r1 = client.post("/api/v1/optimization/analyze", json={"fileId": fid_rl}, headers=hdr_rl)
        r2 = client.post("/api/v1/optimization/analyze", json={"fileId": fid_rl}, headers=hdr_rl)
        r3 = client.post("/api/v1/optimization/analyze", json={"fileId": fid_rl}, headers=hdr_rl)
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 429
    finally:
        settings.RATE_LIMIT_JOBS_PER_MIN = orig_limit


def test_aud02_idempotency_scoping_and_expiration(client: TestClient) -> None:
    hdr_a = _register_and_login(client, "idem_a")
    hdr_b = _register_and_login(client, "idem_b")
    fid_a = _upload_for(client, hdr_a)
    fid_b = _upload_for(client, hdr_b)

    shared_key = "shared-idem-key-123"
    payload_a = {
        "toolId": "rotate-pdf",
        "files": [{"fileId": fid_a, "filename": "a.pdf"}],
        "parameters": {"angle": 90},
    }
    payload_b = {
        "toolId": "rotate-pdf",
        "files": [{"fileId": fid_b, "filename": "b.pdf"}],
        "parameters": {"angle": 90},
    }

    hdr_a_idem = {**hdr_a, "Idempotency-Key": shared_key}
    hdr_b_idem = {**hdr_b, "Idempotency-Key": shared_key}
    res_a1 = client.post("/api/v1/jobs", json=payload_a, headers=hdr_a_idem)
    res_a2 = client.post("/api/v1/jobs", json=payload_a, headers=hdr_a_idem)
    assert res_a1.status_code == 202 and res_a2.status_code == 202
    assert res_a1.json()["jobId"] == res_a2.json()["jobId"]

    # Different user with same idempotency key gets their own separate job
    res_b = client.post("/api/v1/jobs", json=payload_b, headers=hdr_b_idem)
    assert res_b.status_code == 202
    assert res_b.json()["jobId"] != res_a1.json()["jobId"]

    # Expire User A's job in DB -> reusing same key creates a NEW job
    repo = get_job_repository()
    past_iso = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
    with repo.db.connection() as conn:
        conn.execute(
            "UPDATE jobs SET status = 'expired', expires_at = ? WHERE job_id = ?;",
            (past_iso, res_a1.json()["jobId"]),
        )

    res_a3 = client.post("/api/v1/jobs", json=payload_a, headers=hdr_a_idem)
    assert res_a3.status_code == 202
    assert UUID(res_a3.json()["jobId"]) != UUID(res_a1.json()["jobId"])


def test_aud05_production_auth_secret_validation() -> None:
    with pytest.raises(ValueError, match="AUTH_SECRET_KEY"):
        Settings(ENVIRONMENT="production", AUTH_SECRET_KEY="", _env_file=None)  # type: ignore[call-arg]

    with pytest.raises(ValueError, match="AUTH_SECRET_KEY"):
        Settings(
            ENVIRONMENT="production",
            AUTH_SECRET_KEY="CHANGE_ME_TO_A_LONG_RANDOM_SECRET",
            _env_file=None,  # type: ignore[call-arg]
        )

    with pytest.raises(ValueError, match="AUTH_SECRET_KEY"):
        Settings(
            ENVIRONMENT="production",
            AUTH_SECRET_KEY="too-short",
            _env_file=None,  # type: ignore[call-arg]
        )

    prod_ok = Settings(
        ENVIRONMENT="production",
        AUTH_SECRET_KEY="kX9-vQ2_mB7-tR4_wZ8-pL5_hN3-dF6_",
        JOB_SECRETS_KEY="aJ4_rT8-cV1_yG6-nS9_eK2-uM7_bH5-",
        AUTH_REQUIRED=True,
        _env_file=None,  # type: ignore[call-arg]
    )
    assert len(prod_ok.AUTH_SECRET_KEY) == 32
