#!/usr/bin/env python3
"""Startup-PDF Catalog and Contract Integrity Validator.

Automated verification script checking:
- Exactly 33 canonical tools in contracts/tool-catalog.json
- 8 canonical product categories
- Required schema fields and enum values
- Route uniqueness and ID uniqueness
- No false availability claims
- Cross-platform catalog synchronization (mobile, backend, documentation)
"""

import json
import sys
from pathlib import Path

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
    "organize": 5,
    "optimize": 2,
    "convert-to-pdf": 5,
    "convert-from-pdf": 5,
    "edit": 6,
    "security": 6,
    "scan": 2,
    "ai": 2,
}

VALID_EXECUTION_MODES = {"local", "browser", "server", "hybrid"}
VALID_STATUSES = {"planned", "in_development", "available", "temporarily_unavailable"}


def find_repo_root() -> Path:
    current = Path(__file__).resolve().parent
    for p in [current, current.parent, *current.parents]:
        if (p / "contracts" / "tool-catalog.json").is_file():
            return p
    raise FileNotFoundError("Could not locate repository root with contracts/tool-catalog.json")


def validate_catalog() -> int:
    root = find_repo_root()
    catalog_path = root / "contracts" / "tool-catalog.json"
    print(f"[*] Validating canonical catalog: {catalog_path}")

    with open(catalog_path, encoding="utf-8") as f:
        data = json.load(f)

    tools = data.get("tools", [])
    count = len(tools)
    if count != 33:
        print(f"[!] FAILED: Expected exactly 33 tools, found {count}")
        return 1
    print(f"[+] Total tool count matches canonical requirement: {count}")

    # Check ID uniqueness and set matching
    found_ids = [t["id"] for t in tools]
    if len(found_ids) != len(set(found_ids)):
        print("[!] FAILED: Duplicate tool IDs detected")
        return 1

    missing = set(REQUIRED_TOOL_IDS) - set(found_ids)
    if missing:
        print(f"[!] FAILED: Missing required tool IDs: {missing}")
        return 1

    extra = set(found_ids) - set(REQUIRED_TOOL_IDS)
    if extra:
        print(f"[!] FAILED: Unexpected tool IDs: {extra}")
        return 1

    print("[+] All 33 canonical tool IDs present and unique")

    # Check category distribution
    cat_counts = {}
    for t in tools:
        cat = t.get("category")
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

    if set(cat_counts.keys()) != set(CANONICAL_CATEGORIES.keys()):
        print(f"[!] FAILED: Categories mismatch. Found {set(cat_counts.keys())}, expected {set(CANONICAL_CATEGORIES.keys())}")
        return 1

    for cat, expected_c in CANONICAL_CATEGORIES.items():
        if cat_counts[cat] != expected_c:
            print(f"[!] FAILED: Category '{cat}' count mismatch. Found {cat_counts[cat]}, expected {expected_c}")
            return 1

    print("[+] All 8 canonical categories match expected distribution")

    # Check tool entries
    seen_routes = set()
    for t in tools:
        tid = t["id"]
        # Required properties
        for prop in [
            "id", "name", "description", "category", "icon", "route",
            "inputTypes", "outputTypes", "executionModes", "requiresNetwork",
            "supportsBatch", "preservesOriginal", "requiresPassword",
            "requiresUserConfirmation", "capabilities", "availability",
            "limitations", "status"
        ]:
            if prop not in t:
                print(f"[!] FAILED: Tool '{tid}' missing required field: {prop}")
                return 1

        # Route check
        route = t["route"]
        if route in seen_routes:
            print(f"[!] FAILED: Route collision: {route}")
            return 1
        seen_routes.add(route)

        # Execution mode check
        for mode in t["executionModes"]:
            if mode not in VALID_EXECUTION_MODES:
                print(f"[!] FAILED: Tool '{tid}' has invalid execution mode: {mode}")
                return 1

        # Status check
        if t["status"] not in VALID_STATUSES:
            print(f"[!] FAILED: Tool '{tid}' has invalid status: {t['status']}")
            return 1
        if t["availability"] not in VALID_STATUSES:
            print(f"[!] FAILED: Tool '{tid}' has invalid availability: {t['availability']}")
            return 1

        verified_tools = {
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

        if tid in verified_tools:
            if t["status"] != "available" or t["availability"] != "available":
                print(f"[!] FAILED: Verified tool '{tid}' must be marked as available")
                return 1
        else:
            if t["status"] == "available" or t["availability"] == "available":
                print(f"[!] FAILED: Tool '{tid}' falsely advertised as available")
                return 1

    print("[+] All tool properties, routes, execution modes, and statuses validated")

    # Verify documentation consistency
    inventory_doc = root / "docs" / "product" / "tool-inventory.md"
    if inventory_doc.is_file():
        doc_content = inventory_doc.read_text(encoding="utf-8")
        for tid in REQUIRED_TOOL_IDS:
            if tid not in doc_content:
                print(f"[!] FAILED: Tool '{tid}' missing from docs/product/tool-inventory.md")
                return 1
        print("[+] docs/product/tool-inventory.md verified consistent with catalog")

    # Verify mobile catalog consistency
    mobile_catalog = root / "mobile" / "lib" / "data" / "local" / "tool_catalog_data.dart"
    if mobile_catalog.is_file():
        mobile_content = mobile_catalog.read_text(encoding="utf-8")
        for tid in REQUIRED_TOOL_IDS:
            if f"id: '{tid}'" not in mobile_content:
                print(f"[!] FAILED: Tool '{tid}' missing from mobile/lib/data/local/tool_catalog_data.dart")
                return 1
        print("[+] mobile tool_catalog_data.dart verified consistent with catalog")

    # Verify OpenAPI contract
    openapi_doc = root / "contracts" / "openapi.yaml"
    if openapi_doc.is_file():
        openapi_text = openapi_doc.read_text(encoding="utf-8")
        for ep in ["/health:", "/tools:", "/jobs:", "/jobs/{job_id}:", "/jobs/{job_id}/result:", "/jobs/{job_id}/cancel:"]:
            if ep not in openapi_text:
                print(f"[!] FAILED: Endpoint '{ep}' missing from contracts/openapi.yaml")
                return 1
        for st in ["queued", "processing", "succeeded", "failed", "cancelled", "expired"]:
            if st not in openapi_text:
                print(f"[!] FAILED: Job status '{st}' missing from contracts/openapi.yaml")
                return 1
        print("[+] contracts/openapi.yaml verified consistent with API specifications")

    print("\n[SUCCESS] ALL CONTRACT AND CATALOG CHECKS PASSED PERFECTLY (33/33 tools, 8/8 categories).")
    return 0


if __name__ == "__main__":
    sys.exit(validate_catalog())
