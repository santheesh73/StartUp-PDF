#!/usr/bin/env python3
"""Startup-PDF Catalog and Contract Integrity Validator.

Automated verification script checking:
- Exactly 33 canonical tools in contracts/tool-catalog.json
- 8 canonical product categories
- Required schema fields and enum values
- Route uniqueness and ID uniqueness
- No availability claim without a real-file test in contracts/verified-tools.json
- Cross-platform catalog synchronization (mobile, backend, documentation)
"""

import json
import re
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


def _evidence_exists(root: Path, test: str) -> bool:
    """Check that `file::test name` names a test that is really in that file."""
    path, _, name = test.partition("::")
    file = root / path
    if not name or not file.is_file():
        return False
    source = file.read_text(encoding="utf-8")
    base = name.split("[")[0]
    if file.suffix == ".py":
        return re.search(rf"^(async )?def {re.escape(base)}\(", source, re.M) is not None
    return name in source


def check_evidence(root: Path) -> list[str]:
    """Return every disagreement between the catalog and contracts/verified-tools.json."""
    catalog = json.loads((root / "contracts" / "tool-catalog.json").read_text(encoding="utf-8"))
    evidence = json.loads((root / "contracts" / "verified-tools.json").read_text(encoding="utf-8"))
    proven = evidence["tools"]
    problems = []
    ids = {t["id"] for t in catalog["tools"]}
    problems += [f"Evidence for unknown tool '{tid}'" for tid in proven if tid not in ids]
    for tool in catalog["tools"]:
        tid = tool["id"]
        statuses = tool["platformStatus"]
        for platform in ("server", "website", "mobile"):
            status = statuses.get(platform)
            tests = proven.get(tid, {}).get(platform, [])
            if status not in VALID_STATUSES:
                problems.append(f"Tool '{tid}' has an invalid {platform} status: {status}")
            if status == "available" and not tests:
                problems.append(f"Tool '{tid}' is available on {platform} without evidence")
            problems += [
                f"Evidence for '{tid}' on {platform} does not exist: {test}"
                for test in tests
                if not _evidence_exists(root, test)
            ]
        proven_somewhere = "available" in statuses.values()
        if (tool["status"] == "available") != proven_somewhere:
            problems.append(f"Tool '{tid}' status disagrees with its platformStatus")
        if tool["availability"] != tool["status"]:
            problems.append(f"Tool '{tid}' availability disagrees with its status")
    mobile = root / "mobile" / "lib" / "data" / "local" / "tool_catalog_data.dart"
    if mobile.is_file():
        names = {"planned": "planned", "inDevelopment": "in_development", "available": "available"}
        found = re.findall(
            r"id: '([a-z0-9-]+)'.*?status: ToolStatus\.(\w+)",
            mobile.read_text(encoding="utf-8"),
            re.S,
        )
        shown = {tid: names.get(status, status) for tid, status in found}
        for tool in catalog["tools"]:
            if shown.get(tool["id"]) != tool["platformStatus"]["mobile"]:
                problems.append(f"The mobile app shows another status for '{tool['id']}'")
    return problems


def inventory(catalog: dict) -> str:
    """The list of tools for people, made from the catalog."""
    names = {"available": "Yes", "in_development": "In development", "planned": "No"}
    lines = [
        "# Tools", "",
        "Made from `contracts/tool-catalog.json` by "
        "`python scripts/validate_catalog.py --write-inventory`. Do not edit.", "",
        '"Yes" means that tests with real files prove it. '
        "`contracts/verified-tools.json` names them.",
    ]
    for category in CANONICAL_CATEGORIES:
        lines += ["", f"## {category}", "", "| Tool | Server | Website | Mobile | Limits |",
                  "| --- | --- | --- | --- | --- |"]
        for tool in catalog["tools"]:
            if tool["category"] == category:
                shown = " | ".join(
                    names[tool["platformStatus"][p]] for p in ("server", "website", "mobile")
                )
                lines.append(f"| {tool['name']} (`{tool['id']}`) | {shown} | "
                             f"{' '.join(tool['limitations'])} |")
    return "\n".join(lines) + "\n"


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
            "limitations", "status", "platformStatus"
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

    print("[+] All tool properties, routes, execution modes, and statuses validated")

    problems = check_evidence(root)
    if problems:
        for problem in problems:
            print(f"[!] FAILED: {problem}")
        return 1
    print("[+] Every available tool has evidence in contracts/verified-tools.json")

    inventory_doc = root / "docs" / "product" / "tool-inventory.md"
    if "--write-inventory" in sys.argv:
        inventory_doc.write_text(inventory(data), encoding="utf-8")
    if inventory_doc.read_text(encoding="utf-8") != inventory(data):
        print("[!] FAILED: docs/product/tool-inventory.md is old. Add --write-inventory")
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
