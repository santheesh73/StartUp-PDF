from fastapi.testclient import TestClient

CANONICAL_CATEGORIES = {
    "organize",
    "optimize",
    "convert-to-pdf",
    "convert-from-pdf",
    "edit",
    "security",
    "scan",
    "ai",
}


def test_list_tools_returns_all_33_tools(client: TestClient) -> None:
    response = client.get("/api/v1/tools")
    assert response.status_code == 200

    data = response.json()
    assert data["count"] == 33
    assert len(data["tools"]) == 33

    # Check structure of tool summaries
    for tool in data["tools"]:
        assert "id" in tool
        assert "name" in tool
        assert "category" in tool
        assert "route" in tool
        assert "executionModes" in tool
        assert "status" in tool
        assert tool["category"] in CANONICAL_CATEGORIES
        assert len(tool["executionModes"]) >= 1
        # Implemented tools are available; planned tools are not available
        implemented_tools = {
            "merge-pdf",
            "split-pdf",
            "remove-pages",
            "extract-pages",
            "organize-pages",
            "rotate-pdf",
            "page-numbers",
            "watermark",
            "crop-pdf",
            "jpg-to-pdf",
            "pdf-to-jpg",
            "compress-pdf",
            "scan-to-pdf",
            "repair-pdf",
            "unlock-pdf",
            "protect-pdf",
            "redact-pdf",
            "ocr-pdf",
            "edit-pdf",
            "pdf-forms",
            "sign-pdf",
            "compare-pdf",
            "pdf-to-pdfa",
            "word-to-pdf",
            "powerpoint-to-pdf",
            "excel-to-pdf",
            "pdf-to-word",
            "pdf-to-powerpoint",
            "pdf-to-excel",
        }
        if tool["id"] in implemented_tools:
            assert tool["status"] == "available"
        else:
            assert tool["status"] != "available"

    # Verify unique IDs
    ids = [t["id"] for t in data["tools"]]
    assert len(ids) == len(set(ids)), "Tool IDs must be unique"
    assert len(ids) == 33

    # Verify routes are unique
    routes = [t["route"] for t in data["tools"]]
    assert len(routes) == len(set(routes)), "Tool routes must be unique"


def test_list_tools_contains_all_8_categories(client: TestClient) -> None:
    response = client.get("/api/v1/tools")
    assert response.status_code == 200

    data = response.json()
    categories = {t["category"] for t in data["tools"]}
    assert categories == CANONICAL_CATEGORIES
