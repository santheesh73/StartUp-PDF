from fastapi.testclient import TestClient


def test_list_tools_returns_all_33_tools(client: TestClient) -> None:
    response = client.get("/api/v1/tools")
    assert response.status_code == 200

    data = response.json()
    assert data["count"] == 33
    assert len(data["tools"]) == 33

    # Check structure of tool summaries
    first_tool = data["tools"][0]
    assert "id" in first_tool
    assert "displayName" in first_tool
    assert "category" in first_tool
    assert "status" in first_tool

    # Verify unique IDs
    ids = [t["id"] for t in data["tools"]]
    assert len(ids) == len(set(ids)), "Tool IDs must be unique"
