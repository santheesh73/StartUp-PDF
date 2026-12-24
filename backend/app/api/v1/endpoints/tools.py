import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

from app.schemas.tool import ToolListResponse, ToolSummary

router = APIRouter()

# Fallback definition for the 33 canonical tools across 8 categories
DEFAULT_TOOLS: list[dict[str, Any]] = [
    # 1. Organize PDF (5)
    {
        "id": "merge-pdf",
        "name": "Merge PDF",
        "displayName": "Merge PDF",
        "category": "organize",
        "icon": "merge",
        "route": "/tools/merge-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "split-pdf",
        "name": "Split PDF",
        "displayName": "Split PDF",
        "category": "organize",
        "icon": "scissors",
        "route": "/tools/split-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "remove-pages",
        "name": "Remove Pages",
        "displayName": "Remove Pages",
        "category": "organize",
        "icon": "trash-2",
        "route": "/tools/remove-pages",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "extract-pages",
        "name": "Extract Pages",
        "displayName": "Extract Pages",
        "category": "organize",
        "icon": "file-output",
        "route": "/tools/extract-pages",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "organize-pages",
        "name": "Organize Pages",
        "displayName": "Organize/Reorder Pages",
        "category": "organize",
        "icon": "layout-grid",
        "route": "/tools/organize-pages",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    # 2. Optimize PDF (2)
    {
        "id": "compress-pdf",
        "name": "Compress PDF",
        "displayName": "Compress PDF",
        "category": "optimize",
        "icon": "minimize-2",
        "route": "/tools/compress-pdf",
        "executionModes": ["local", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "repair-pdf",
        "name": "Repair PDF",
        "displayName": "Repair PDF",
        "category": "optimize",
        "icon": "wrench",
        "route": "/tools/repair-pdf",
        "executionModes": ["local", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    # 3. Convert to PDF (5)
    {
        "id": "jpg-to-pdf",
        "name": "JPG to PDF",
        "displayName": "JPG to PDF",
        "category": "convert-to-pdf",
        "icon": "image",
        "route": "/tools/jpg-to-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "word-to-pdf",
        "name": "Word to PDF",
        "displayName": "Word to PDF",
        "category": "convert-to-pdf",
        "icon": "file-text",
        "route": "/tools/word-to-pdf",
        "executionModes": ["server"],
        "requiresNetwork": True,
        "status": "available",
    },
    {
        "id": "powerpoint-to-pdf",
        "name": "PowerPoint to PDF",
        "displayName": "PowerPoint to PDF",
        "category": "convert-to-pdf",
        "icon": "presentation",
        "route": "/tools/powerpoint-to-pdf",
        "executionModes": ["server"],
        "requiresNetwork": True,
        "status": "available",
    },
    {
        "id": "excel-to-pdf",
        "name": "Excel to PDF",
        "displayName": "Excel to PDF",
        "category": "convert-to-pdf",
        "icon": "sheet",
        "route": "/tools/excel-to-pdf",
        "executionModes": ["server"],
        "requiresNetwork": True,
        "status": "available",
    },
    {
        "id": "html-to-pdf",
        "name": "HTML to PDF",
        "displayName": "HTML to PDF",
        "category": "convert-to-pdf",
        "icon": "code",
        "route": "/tools/html-to-pdf",
        "executionModes": ["server"],
        "requiresNetwork": True,
        "status": "planned",
    },
    # 4. Convert from PDF (5)
    {
        "id": "pdf-to-jpg",
        "name": "PDF to JPG",
        "displayName": "PDF to JPG",
        "category": "convert-from-pdf",
        "icon": "image",
        "route": "/tools/pdf-to-jpg",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "pdf-to-word",
        "name": "PDF to Word",
        "displayName": "PDF to Word",
        "category": "convert-from-pdf",
        "icon": "file-text",
        "route": "/tools/pdf-to-word",
        "executionModes": ["server"],
        "requiresNetwork": True,
        "status": "available",
    },
    {
        "id": "pdf-to-powerpoint",
        "name": "PDF to PowerPoint",
        "displayName": "PDF to PowerPoint",
        "category": "convert-from-pdf",
        "icon": "presentation",
        "route": "/tools/pdf-to-powerpoint",
        "executionModes": ["server"],
        "requiresNetwork": True,
        "status": "available",
    },
    {
        "id": "pdf-to-excel",
        "name": "PDF to Excel",
        "displayName": "PDF to Excel",
        "category": "convert-from-pdf",
        "icon": "sheet",
        "route": "/tools/pdf-to-excel",
        "executionModes": ["server"],
        "requiresNetwork": True,
        "status": "available",
    },
    {
        "id": "pdf-to-markdown",
        "name": "PDF to Markdown",
        "displayName": "PDF to Markdown",
        "category": "convert-from-pdf",
        "icon": "file-code",
        "route": "/tools/pdf-to-markdown",
        "executionModes": ["local", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    # 5. Edit PDF (6)
    {
        "id": "rotate-pdf",
        "name": "Rotate PDF",
        "displayName": "Rotate PDF",
        "category": "edit",
        "icon": "rotate-cw",
        "route": "/tools/rotate-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "page-numbers",
        "name": "Page Numbers",
        "displayName": "Page Numbers",
        "category": "edit",
        "icon": "hash",
        "route": "/tools/page-numbers",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    {
        "id": "watermark",
        "name": "Watermark",
        "displayName": "Watermark",
        "category": "edit",
        "icon": "droplet",
        "route": "/tools/watermark",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "crop-pdf",
        "name": "Crop PDF",
        "displayName": "Crop PDF",
        "category": "edit",
        "icon": "crop",
        "route": "/tools/crop-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    {
        "id": "edit-pdf",
        "name": "Edit PDF",
        "displayName": "Edit PDF",
        "category": "edit",
        "icon": "edit-3",
        "route": "/tools/edit-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    {
        "id": "pdf-forms",
        "name": "PDF Forms",
        "displayName": "PDF Forms",
        "category": "edit",
        "icon": "check-square",
        "route": "/tools/pdf-forms",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    # 6. Security and document integrity (6)
    {
        "id": "unlock-pdf",
        "name": "Unlock PDF",
        "displayName": "Unlock PDF",
        "category": "security",
        "icon": "unlock",
        "route": "/tools/unlock-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "protect-pdf",
        "name": "Protect PDF",
        "displayName": "Protect PDF",
        "category": "security",
        "icon": "lock",
        "route": "/tools/protect-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "sign-pdf",
        "name": "Sign PDF",
        "displayName": "Sign PDF",
        "category": "security",
        "icon": "pen-tool",
        "route": "/tools/sign-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "redact-pdf",
        "name": "Redact PDF",
        "displayName": "Redact PDF",
        "category": "security",
        "icon": "eye-off",
        "route": "/tools/redact-pdf",
        "executionModes": ["local", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    {
        "id": "compare-pdf",
        "name": "Compare PDF",
        "displayName": "Compare PDF",
        "category": "security",
        "icon": "git-compare",
        "route": "/tools/compare-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    {
        "id": "pdf-to-pdfa",
        "name": "Convert PDF to PDF/A",
        "displayName": "Convert PDF to PDF/A",
        "category": "security",
        "icon": "archive",
        "route": "/tools/pdf-to-pdfa",
        "executionModes": ["local", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    # 7. Scan and recognition (2)
    {
        "id": "scan-to-pdf",
        "name": "Scan to PDF",
        "displayName": "Scan to PDF",
        "category": "scan",
        "icon": "camera",
        "route": "/tools/scan-to-pdf",
        "executionModes": ["local"],
        "requiresNetwork": False,
        "status": "planned",
    },
    {
        "id": "ocr-pdf",
        "name": "OCR PDF",
        "displayName": "OCR PDF",
        "category": "scan",
        "icon": "scan-text",
        "route": "/tools/ocr-pdf",
        "executionModes": ["local", "server"],
        "requiresNetwork": False,
        "status": "in_development",
    },
    # 8. AI and language (2)
    {
        "id": "ai-summarizer",
        "name": "AI Summarizer",
        "displayName": "AI Summarizer",
        "category": "ai",
        "icon": "sparkles",
        "route": "/tools/ai-summarizer",
        "executionModes": ["local", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
    {
        "id": "translate-pdf",
        "name": "Translate PDF",
        "displayName": "Translate PDF",
        "category": "ai",
        "icon": "languages",
        "route": "/tools/translate-pdf",
        "executionModes": ["local", "server"],
        "requiresNetwork": False,
        "status": "planned",
    },
]


def _load_tool_catalog() -> list[ToolSummary]:
    catalog_path = None
    for p in Path(__file__).resolve().parents:
        cand = p / "contracts" / "tool-catalog.json"
        if cand.is_file():
            catalog_path = cand
            break

    if catalog_path and catalog_path.is_file():
        try:
            with open(catalog_path, encoding="utf-8") as f:
                data = json.load(f)
                return [
                    ToolSummary(
                        id=t["id"],
                        name=t.get("name", t.get("displayName", t["id"])),
                        displayName=t.get("displayName"),
                        category=t["category"],
                        icon=t.get("icon"),
                        route=t.get("route", f"/tools/{t['id']}"),
                        executionModes=t.get("executionModes", ["server"]),
                        requiresNetwork=t.get("requiresNetwork", False),
                        status=t["status"],
                    )
                    for t in data.get("tools", [])
                ]
        except Exception:
            pass

    return [ToolSummary.model_validate(item) for item in DEFAULT_TOOLS]


@router.get("/tools", response_model=ToolListResponse)
async def list_tools() -> ToolListResponse:
    """Return the catalog of PDF tools matching the OpenAPI contract."""
    tools = _load_tool_catalog()
    return ToolListResponse(count=len(tools), tools=tools)
