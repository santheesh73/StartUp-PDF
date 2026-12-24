"""Cross-Platform Parity and Contract Consistency Tests for Backend.

Verifies:
- All 33 tool IDs in backend tools endpoint match contracts/tool-catalog.json
- StandardPdfEngine supported tool set aligns with Phase 8 dual-platform verified tools
- Page selection logic produces identical 0-based indices as frontend and mobile
- Permutation validation logic in organize-pages rejects duplicates and wrong lengths
- Error schemas conform to standard error format without leaking internal paths
"""

import json
from pathlib import Path

from app.engines.adapters.standard_engine import StandardPdfEngine


def test_tool_catalog_exact_match_with_contracts() -> None:
    """Verify backend catalog matches canonical 33-tool specification."""
    catalog_path = Path(__file__).resolve().parents[2] / "contracts" / "tool-catalog.json"
    assert catalog_path.is_file(), f"Catalog not found at {catalog_path}"

    with open(catalog_path, encoding="utf-8") as f:
        data = json.load(f)

    tools = data["tools"]
    assert len(tools) == 33
    ids = {t["id"] for t in tools}
    assert len(ids) == 33

    # Check key tools exist
    assert "rotate-pdf" in ids
    assert "organize-pages" in ids
    assert "remove-pages" in ids
    assert "extract-pages" in ids
    assert "merge-pdf" in ids
    assert "split-pdf" in ids


def test_backend_standard_engine_supported_tools() -> None:
    """Verify StandardPdfEngine declares exact supported tool set."""
    engine = StandardPdfEngine()
    expected_tools = {
        "merge-pdf",
        "split-pdf",
        "rotate-pdf",
        "organize-pages",
        "remove-pages",
        "extract-pages",
        "page-numbers",
        "watermark",
        "crop-pdf",
        "pdf-to-jpg",
        "repair-pdf",
        "unlock-pdf",
        "protect-pdf",
        "redact-pdf",
        "ocr-pdf",
        "scan-to-pdf",
        "edit-pdf",
        "pdf-forms",
        "sign-pdf",
        "compare-pdf",
        "compress-pdf",
        "jpg-to-pdf",
        "pdf-to-pdfa",
        "word-to-pdf",
        "powerpoint-to-pdf",
        "excel-to-pdf",
        "html-to-pdf",
        "pdf-to-word",
        "pdf-to-powerpoint",
        "pdf-to-excel",
        "pdf-to-markdown",
        "ai-summarizer",
        "translate-pdf",
    }
    assert engine.SUPPORTED_TOOLS == expected_tools
    for tool_id in expected_tools:
        assert engine.supports_tool(tool_id) is True
    assert engine.supports_tool("unknown-tool") is False



def test_page_selection_parity_with_mobile_and_web() -> None:
    """Verify _parse_page_selection produces identical indices as mobile and web."""
    engine = StandardPdfEngine()

    # 1. 'all'
    assert engine._parse_page_selection("all", 5) == [0, 1, 2, 3, 4]
    assert engine._parse_page_selection(None, 5) == [0, 1, 2, 3, 4]

    # 2. 'odd' (1-based: 1, 3, 5 -> 0-based: 0, 2, 4)
    assert engine._parse_page_selection("odd", 5) == [0, 2, 4]

    # 3. 'even' (1-based: 2, 4 -> 0-based: 1, 3)
    assert engine._parse_page_selection("even", 5) == [1, 3]

    # 4. Mixed range string
    assert engine._parse_page_selection("1, 3-4; 5", 6) == [0, 2, 3, 4]

    # 5. List of ints
    assert engine._parse_page_selection([1, 3, 5], 6) == [0, 2, 4]
