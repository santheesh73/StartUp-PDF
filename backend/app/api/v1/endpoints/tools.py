import json
from pathlib import Path
from fastapi import APIRouter
from app.schemas.tool import ToolListResponse, ToolSummary

router = APIRouter()

# Fallback definition for the 33 canonical tools
DEFAULT_TOOLS: list[dict[str, str]] = [
    {"id": "merge-pdf", "displayName": "Merge PDF", "category": "organize", "status": "under_evaluation"},
    {"id": "split-pdf", "displayName": "Split PDF", "category": "organize", "status": "under_evaluation"},
    {"id": "remove-pages", "displayName": "Remove Pages", "category": "organize", "status": "under_evaluation"},
    {"id": "extract-pages", "displayName": "Extract Pages", "category": "organize", "status": "under_evaluation"},
    {"id": "organize-pages", "displayName": "Organize/Reorder Pages", "category": "organize", "status": "planned"},
    {"id": "scan-to-pdf", "displayName": "Scan to PDF", "category": "organize", "status": "planned"},
    {"id": "compress-pdf", "displayName": "Compress PDF", "category": "optimize", "status": "under_evaluation"},
    {"id": "repair-pdf", "displayName": "Repair PDF", "category": "optimize", "status": "planned"},
    {"id": "ocr-pdf", "displayName": "OCR PDF", "category": "optimize", "status": "under_evaluation"},
    {"id": "jpg-to-pdf", "displayName": "JPG to PDF", "category": "convert_to_pdf", "status": "under_evaluation"},
    {"id": "word-to-pdf", "displayName": "Word to PDF", "category": "convert_to_pdf", "status": "planned"},
    {"id": "powerpoint-to-pdf", "displayName": "PowerPoint to PDF", "category": "convert_to_pdf", "status": "planned"},
    {"id": "excel-to-pdf", "displayName": "Excel to PDF", "category": "convert_to_pdf", "status": "planned"},
    {"id": "html-to-pdf", "displayName": "HTML to PDF", "category": "convert_to_pdf", "status": "planned"},
    {"id": "pdf-to-jpg", "displayName": "PDF to JPG", "category": "convert_from_pdf", "status": "under_evaluation"},
    {"id": "pdf-to-word", "displayName": "PDF to Word", "category": "convert_from_pdf", "status": "planned"},
    {"id": "pdf-to-powerpoint", "displayName": "PDF to PowerPoint", "category": "convert_from_pdf", "status": "planned"},
    {"id": "pdf-to-excel", "displayName": "PDF to Excel", "category": "convert_from_pdf", "status": "planned"},
    {"id": "pdf-to-pdfa", "displayName": "PDF to PDF/A", "category": "convert_from_pdf", "status": "planned"},
    {"id": "rotate-pdf", "displayName": "Rotate PDF", "category": "edit", "status": "under_evaluation"},
    {"id": "page-numbers", "displayName": "Page Numbers", "category": "edit", "status": "planned"},
    {"id": "watermark", "displayName": "Watermark", "category": "edit", "status": "under_evaluation"},
    {"id": "crop-pdf", "displayName": "Crop PDF", "category": "edit", "status": "planned"},
    {"id": "edit-pdf", "displayName": "Edit PDF", "category": "edit", "status": "planned"},
    {"id": "pdf-forms", "displayName": "PDF Forms", "category": "edit", "status": "planned"},
    {"id": "unlock-pdf", "displayName": "Unlock PDF", "category": "security", "status": "under_evaluation"},
    {"id": "protect-pdf", "displayName": "Protect PDF", "category": "security", "status": "under_evaluation"},
    {"id": "sign-pdf", "displayName": "Sign PDF", "category": "security", "status": "under_evaluation"},
    {"id": "redact-pdf", "displayName": "Redact PDF", "category": "security", "status": "under_evaluation"},
    {"id": "compare-pdf", "displayName": "Compare PDF", "category": "security", "status": "planned"},
    {"id": "ai-summarizer", "displayName": "AI Summarizer", "category": "intelligence", "status": "planned"},
    {"id": "translate-pdf", "displayName": "Translate PDF", "category": "intelligence", "status": "planned"},
    {"id": "pdf-to-markdown", "displayName": "PDF to Markdown", "category": "intelligence", "status": "under_evaluation"},
]


def _load_tool_catalog() -> list[ToolSummary]:
    catalog_path = Path(__file__).resolve().parents[5] / "contracts" / "tool-catalog.json"
    if catalog_path.is_file():
        try:
            with open(catalog_path, encoding="utf-8") as f:
                data = json.load(f)
                return [
                    ToolSummary(
                        id=t["id"],
                        displayName=t["displayName"],
                        category=t["category"],
                        status=t["status"],
                    )
                    for t in data.get("tools", [])
                ]
        except Exception:
            pass

    return [ToolSummary(**item) for item in DEFAULT_TOOLS]


@router.get("/tools", response_model=ToolListResponse)
async def list_tools() -> ToolListResponse:
    """Return the catalog of PDF tools matching the OpenAPI contract."""
    tools = _load_tool_catalog()
    return ToolListResponse(count=len(tools), tools=tools)
