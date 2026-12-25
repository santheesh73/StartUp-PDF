"""Phase 4: the published contract, and sign-in with a cookie."""

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.contract import contract
from app.main import app

ROOT = Path(__file__).resolve().parents[2]
SITE = {"Origin": settings.CORS_ORIGINS[0]}
PERSON = {"email": "person@example.com", "password": "Password123!"}


def test_published_contract_is_that_of_the_server() -> None:
    published = yaml.safe_load((ROOT / "contracts" / "openapi.yaml").read_text(encoding="utf-8"))
    assert published == contract(), "Run: python scripts/generate_openapi.py"


def test_contract_addresses_work() -> None:
    """Paths are relative to a server URL that already ends in /api/v1."""
    published = contract()
    base = published["servers"][0]["url"]  # type: ignore[index]
    served = set(app.openapi()["paths"])
    for path in published["paths"]:  # type: ignore[attr-defined]
        assert not path.startswith("/api") and f"{base}{path}" in served


@pytest.fixture
def browser(isolated_test_environment: None) -> TestClient:
    client = TestClient(app, base_url="https://api.example.com")
    assert client.post("/api/v1/auth/register", json=PERSON).status_code == 201
    return client


def test_refresh_token_is_only_in_a_protected_cookie(browser: TestClient) -> None:
    response = browser.post("/api/v1/auth/login", json=PERSON)
    assert "refresh" not in response.text.lower()
    cookie = response.headers["set-cookie"]
    for part in ("HttpOnly", "Secure", "SameSite=strict", "Path=/api/v1/auth"):
        assert part in cookie


def test_refresh_needs_a_known_origin(browser: TestClient) -> None:
    browser.post("/api/v1/auth/login", json=PERSON)
    for headers in ({}, {"Origin": "https://evil.example"}, {"Origin": "null"}):
        response = browser.post("/api/v1/auth/refresh", headers=headers)
        assert (response.status_code, response.json()["code"]) == (403, "ORIGIN_NOT_ALLOWED")
    token = browser.post("/api/v1/auth/refresh", headers=SITE).json()["accessToken"]
    me = browser.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == PERSON["email"]


def test_refresh_token_works_once(browser: TestClient) -> None:
    browser.post("/api/v1/auth/login", json=PERSON)
    old = browser.cookies["refresh_token"]
    assert browser.post("/api/v1/auth/refresh", headers=SITE).status_code == 200
    thief = TestClient(app, base_url="https://api.example.com")
    thief.cookies.set("refresh_token", old)
    assert thief.post("/api/v1/auth/refresh", headers=SITE).status_code == 401


def test_sign_out_works_after_the_access_token_expired(browser: TestClient) -> None:
    browser.post("/api/v1/auth/login", json=PERSON)
    old = browser.cookies["refresh_token"]
    assert browser.post("/api/v1/auth/logout", headers=SITE).status_code == 200
    assert "refresh_token" not in browser.cookies
    browser.cookies.set("refresh_token", old)
    assert browser.post("/api/v1/auth/refresh", headers=SITE).status_code == 401


def test_validation_errors_do_not_repeat_the_input(browser: TestClient) -> None:
    response = browser.post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": {"x": "my-secret"}}
    )
    assert response.status_code == 422
    assert "my-secret" not in response.text
