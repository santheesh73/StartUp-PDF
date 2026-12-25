from fastapi.testclient import TestClient


def test_health_check_returns_honest_status(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "timestamp" in data
    assert "engines" in data

    # Verify that active engines are honestly reported
    engines = data["engines"]
    assert engines["pdf_core"] == "available"
    assert engines["converters"] == "available"
    assert engines["storage"] == "available"


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "Startup-PDF" in data["message"]
