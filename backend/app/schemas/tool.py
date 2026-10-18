from pydantic import BaseModel, Field


class ToolSummary(BaseModel):
    id: str = Field(..., description="Stable tool identifier")
    displayName: str = Field(..., description="Human-readable tool title")
    category: str = Field(..., description="Tool grouping category")
    status: str = Field(..., description="Implementation and verification status")


class ToolListResponse(BaseModel):
    count: int = Field(..., description="Total count of available tools")
    tools: list[ToolSummary] = Field(..., description="List of tools matching contract")
