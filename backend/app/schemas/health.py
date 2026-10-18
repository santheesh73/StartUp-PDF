from datetime import datetime, timezone
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(..., description="Overall service status (healthy, degraded, unhealthy)")
    version: str = Field(..., description="API service semantic version")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Current server UTC timestamp",
    )
    environment: str = Field(..., description="Active runtime environment")
    engines: dict[str, str] = Field(
        default_factory=dict,
        description="Operational state of configured processing engines",
    )
