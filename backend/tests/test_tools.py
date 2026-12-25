from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.catalog import CatalogError, load_catalog
from app.core.config import settings
from app.main import app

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
        assert set(tool["platformStatus"]) == {"server", "website", "mobile"}
        # Available means proven on at least one platform (see test_contracts_and_catalog.py)
        assert (tool["status"] == "available") == (
            "available" in tool["platformStatus"].values()
        )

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


def test_missing_catalog_stops_startup(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(settings, "CATALOG_PATH", str(tmp_path / "missing.json"))
    load_catalog.cache_clear()
    try:
        with pytest.raises(CatalogError), TestClient(app):
            pass
    finally:
        monkeypatch.undo()
        load_catalog.cache_clear()
