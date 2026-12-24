import json
from pathlib import Path

import pytest

REQUIRED_TOOL_IDS = [
    # Organize PDF (5)
    "merge-pdf",
    "split-pdf",
    "remove-pages",
    "extract-pages",
    "organize-pages",
    # Optimize PDF (2)
    "compress-pdf",
    "repair-pdf",
    # Convert to PDF (5)
    "jpg-to-pdf",
    "word-to-pdf",
    "powerpoint-to-pdf",
    "excel-to-pdf",
    "html-to-pdf",
    # Convert from PDF (5)
    "pdf-to-jpg",
    "pdf-to-word",
    "pdf-to-powerpoint",
    "pdf-to-excel",
    "pdf-to-markdown",
    # Edit PDF (6)
    "rotate-pdf",
    "page-numbers",
    "watermark",
    "crop-pdf",
    "edit-pdf",
    "pdf-forms",
    # Security and document integrity (6)
    "unlock-pdf",
    "protect-pdf",
    "sign-pdf",
    "redact-pdf",
    "compare-pdf",
    "pdf-to-pdfa",
    # Scan and recognition (2)
    "scan-to-pdf",
    "ocr-pdf",
    # AI and language (2)
    "ai-summarizer",
    "translate-pdf",
]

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

VALID_EXECUTION_MODES = {"local", "browser", "server", "hybrid"}
VALID_STATUSES = {"planned", "in_development", "available", "temporarily_unavailable"}


def _get_repo_root() -> Path:
    for p in Path(__file__).resolve().parents:
        if (p / "contracts" / "tool-catalog.json").is_file():
            return p
    raise FileNotFoundError("Could not find repository root containing contracts/tool-catalog.json")


@pytest.fixture
def repo_root() -> Path:
    return _get_repo_root()


@pytest.fixture
def catalog_data(repo_root: Path) -> dict:
    catalog_file = repo_root / "contracts" / "tool-catalog.json"
    with open(catalog_file, encoding="utf-8") as f:
        return json.load(f)


def test_catalog_exact_tool_count(catalog_data: dict) -> None:
    tools = catalog_data.get("tools", [])
    assert len(tools) == 33, f"Expected exactly 33 tools, found {len(tools)}"


def test_catalog_all_required_tool_ids_present_and_unique(catalog_data: dict) -> None:
    tools = catalog_data.get("tools", [])
    found_ids = [t["id"] for t in tools]

    # Verify uniqueness
    assert len(found_ids) == len(set(found_ids)), "Duplicate tool IDs detected in catalog"

    # Verify set equality with required tool list
    assert set(found_ids) == set(REQUIRED_TOOL_IDS)


def test_catalog_canonical_categories(catalog_data: dict) -> None:
    tools = catalog_data.get("tools", [])
    found_categories = {t["category"] for t in tools}
    assert found_categories == CANONICAL_CATEGORIES

    category_counts = {}
    for t in tools:
        category_counts[t["category"]] = category_counts.get(t["category"], 0) + 1

    assert category_counts["organize"] == 5
    assert category_counts["optimize"] == 2
    assert category_counts["convert-to-pdf"] == 5
    assert category_counts["convert-from-pdf"] == 5
    assert category_counts["edit"] == 6
    assert category_counts["security"] == 6
    assert category_counts["scan"] == 2
    assert category_counts["ai"] == 2


def test_catalog_tool_properties_and_enums(catalog_data: dict) -> None:
    tools = catalog_data.get("tools", [])
    seen_routes = set()

    for tool in tools:
        # Required fields check
        for required_prop in [
            "id",
            "name",
            "description",
            "category",
            "icon",
            "route",
            "inputTypes",
            "outputTypes",
            "executionModes",
            "requiresNetwork",
            "supportsBatch",
            "preservesOriginal",
            "requiresPassword",
            "requiresUserConfirmation",
            "capabilities",
            "availability",
            "limitations",
            "status",
        ]:
            assert (
                required_prop in tool
            ), f"Tool '{tool.get('id')}' missing required field: {required_prop}"

        # Route collision check
        assert (
            tool["route"] not in seen_routes
        ), f"Duplicate route '{tool['route']}' for tool {tool['id']}"
        seen_routes.add(tool["route"])
        assert tool["route"].startswith(
            "/tools/"
        ), f"Route '{tool['route']}' does not start with /tools/"

        # Execution modes check
        for mode in tool["executionModes"]:
            assert (
                mode in VALID_EXECUTION_MODES
            ), f"Invalid execution mode '{mode}' in tool {tool['id']}"

        # Status check - honest status: implemented tools are available, rest are planned
        assert tool["status"] in VALID_STATUSES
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
            assert tool["availability"] == "available"
        else:
            assert tool["status"] != "available"
            assert tool["availability"] != "available"


def test_tool_inventory_markdown_matches_catalog(repo_root: Path, catalog_data: dict) -> None:
    inventory_file = repo_root / "docs" / "product" / "tool-inventory.md"
    assert inventory_file.is_file(), "docs/product/tool-inventory.md missing"

    content = inventory_file.read_text(encoding="utf-8")
    for tool_id in REQUIRED_TOOL_IDS:
        assert (
            f"`{tool_id}`" in content or tool_id in content
        ), f"Tool ID '{tool_id}' missing from tool-inventory.md"


def test_openapi_contract_file_validity(repo_root: Path) -> None:
    openapi_file = repo_root / "contracts" / "openapi.yaml"
    assert openapi_file.is_file(), "contracts/openapi.yaml missing"

    text = openapi_file.read_text(encoding="utf-8")
    # Verify critical endpoints exist
    assert "/health:" in text
    assert "/tools:" in text
    assert "/jobs:" in text
    assert "/jobs/{job_id}:" in text
    assert "/jobs/{job_id}/result:" in text
    assert "/jobs/{job_id}/cancel:" in text

    # Verify canonical job states are documented
    for st in ["queued", "processing", "succeeded", "failed", "cancelled", "expired"]:
        assert st in text


def test_mobile_catalog_matches_contract(repo_root: Path) -> None:
    mobile_catalog_file = (
        repo_root / "mobile" / "lib" / "data" / "local" / "tool_catalog_data.dart"
    )
    assert mobile_catalog_file.is_file(), "mobile tool_catalog_data.dart missing"

    content = mobile_catalog_file.read_text(encoding="utf-8")
    for tool_id in REQUIRED_TOOL_IDS:
        assert (
            f"id: '{tool_id}'" in content
        ), f"Tool ID '{tool_id}' missing from mobile tool_catalog_data.dart"
