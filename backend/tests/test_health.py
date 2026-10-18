from fastapi.testclient import TestClient


def test_health_check_returns_honest_status(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "timestamp" in data
    assert "engines" in data

    # Verify that engines are honestly reported as under_evaluation or not_configured in Phase 1
    engines = data["engines"]
    assert engines["pdf_core"] == "under_evaluation"
    assert engines["ocr"] == "not_configured"
    assert engines["converters"] == "not_configured"


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "Startup-PDF" in data["message"]
