from pydantic import BaseModel, Field


class ToolSummary(BaseModel):
    id: str = Field(..., description="Stable tool identifier")
    name: str = Field(..., description="Canonical tool name")
    displayName: str | None = Field(default=None, description="Human-readable tool title")
    category: str = Field(..., description="Tool grouping category")
    icon: str | None = Field(default=None, description="Icon identifier")
    route: str = Field(..., description="Application route URL for the tool")
    executionModes: list[str] = Field(
        default_factory=lambda: ["server"],
        description="Supported execution modes (local, browser, server, hybrid)",
    )
    requiresNetwork: bool = Field(
        default=False,
        description="Whether tool strictly requires internet access",
    )
    status: str = Field(..., description="Implementation and verification status")


class ToolListResponse(BaseModel):
    count: int = Field(..., description="Total count of available tools")
    tools: list[ToolSummary] = Field(..., description="List of tools matching contract")
