"""Phase 7 review: other people's files, and requests that are made to hurt the server."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from tests.test_job_safety import ended, start, upload

API = "/api/v1"
PASSWORD = "Correct-horse-9!"
# These have no file or job of a person
OPEN = {"/auth/", "/health", "/tools", "/metrics", "/files/upload", "/certificate/self-signed"}


def sign_up(client: TestClient, email: str) -> dict[str, str]:
    account = {"email": email, "password": PASSWORD}
    assert client.post(f"{API}/auth/register", json=account).status_code == 201
    token = client.post(f"{API}/auth/login", json=account).json()["accessToken"]
    client.cookies.clear()
    return {"Authorization": f"Bearer {token}"}


def example(schema: Any, name: str, file_id: str) -> Any:
    """A value that the API accepts, with the id of the file wherever a file is named."""
    if "$ref" in schema:
        schema = app.openapi()["components"]["schemas"][schema["$ref"].rpartition("/")[2]]
    if "anyOf" in schema:
        schema = schema["anyOf"][0]
    if "properties" in schema:
        return {
            key: example(value, key, file_id) for key, value in schema["properties"].items()
            if key in schema.get("required", []) or "file" in key.lower()
        }
    if schema.get("type") == "array":
        return [example(schema["items"], name, file_id)] * max(1, schema.get("minItems", 1))
    if "file" in name.lower() and "name" not in name.lower():
        return file_id
    known = {"toolId": "rotate-pdf", "targetLanguage": "Tamil", "userConsent": True}
    kinds = {"string": "x.pdf", "integer": 1, "number": 1, "boolean": True}
    return known.get(name) or kinds.get(schema.get("type"), {})


@pytest.fixture
def private(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, ...]]:
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)
    owner, other = sign_up(client, "owner@example.com"), sign_up(client, "other@example.com")
    client.headers.update(owner)
    file_id = upload(client).json()["fileId"]
    job_id = start(client, "rotate-pdf", {"angle": 90})
    result = ended(client, job_id)["result"]["outputFileId"]
    del client.headers["Authorization"]
    yield client, owner, other, file_id, job_id, result


def test_no_address_gives_away_the_files_of_others(private: tuple[Any, ...]) -> None:
    client, owner, other, file_id, job_id, result = private
    tried = 0
    for path, methods in app.openapi()["paths"].items():
        if any(part in path for part in OPEN):
            continue
        for method, operation in methods.items():
            body = operation.get("requestBody", {}).get("content", {}).get("application/json")
            for file in (file_id, result):
                request: dict[str, Any] = {"params": {
                    p["name"]: example(p["schema"], p["name"], file)
                    for p in operation.get("parameters", []) if p["in"] == "query"
                }}
                if body:
                    request["json"] = example(body["schema"], "", file)
                url = path.replace("{job_id}", job_id).replace("{file_id}", file)
                assert "{" not in url
                answer = client.request(method, url, headers=other, **request)
                assert answer.status_code == 403, (method, path, answer.text)
                assert client.request(method, url, **request).status_code == 401, (method, path)
                tried += 1
    assert tried >= 40
    assert client.get(f"{API}/jobs/{job_id}/download", headers=owner).status_code == 200


def test_one_own_file_does_not_open_the_file_of_another(private: tuple[Any, ...]) -> None:
    client, _, other, file_id, _, _ = private
    own = upload(client, headers=other).json()["fileId"]
    for files in ([own, file_id], [file_id, own]):
        answer = client.post(f"{API}/jobs", headers=other, json={
            "toolId": "merge-pdf", "parameters": {},
            "files": [{"fileId": f, "filename": "a.pdf"} for f in files],
        })
        assert answer.status_code == 403


@pytest.mark.parametrize("announced", [True, False])
def test_large_requests_are_refused_early(client: TestClient, announced: bool) -> None:
    sent = 0

    def parts() -> Iterator[bytes]:
        nonlocal sent
        yield b'{"toolId": "'
        for _ in range(200):
            sent += 1
            yield b"a" * 1024 * 1024

    content: Any = b"a" * (settings.MAX_REQUEST_BYTES + 1) if announced else parts()
    answer = client.post(
        f"{API}/jobs", content=content, headers={"Content-Type": "application/json"}
    )
    assert answer.status_code == 413
    assert answer.json()["code"] == "REQUEST_TOO_LARGE"


def test_deeply_nested_requests_are_refused(client: TestClient) -> None:
    headers = {"Content-Type": "application/json"}
    nested = '{"a":' * 5000 + "1" + "}" * 5000
    for content in (
        "[" * 200_000,
        '{"toolId": "rotate-pdf", "files": [], "parameters": ' + nested + "}",
    ):
        answer = client.post(f"{API}/jobs", content=content, headers=headers)
        assert 400 <= answer.status_code < 500
        assert answer.json()["code"]
