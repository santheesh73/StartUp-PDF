from fastapi import APIRouter

from app.core.catalog import load_catalog
from app.schemas.tool import ToolListResponse, ToolSummary

router = APIRouter()


@router.get("/tools", response_model=ToolListResponse)
async def list_tools() -> ToolListResponse:
    """Return the catalog of PDF tools with their status on each platform."""
    tools = [ToolSummary.model_validate(tool) for tool in load_catalog().values()]
    return ToolListResponse(count=len(tools), tools=tools)
