from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    code: str = Field(..., description="Stable machine-readable error code")
    error: str | None = Field(default=None, description="Legacy alias for error code")
    message: str = Field(..., description="Safe human-readable explanation")
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Structured field-level or contextual details",
    )
    correlationId: str | None = Field(
        default=None,
        description="Correlation ID for end-to-end tracing",
    )
    retryable: bool = Field(
        default=False,
        description="Indicates whether client may safely retry request",
    )

    def model_post_init(self, __context: Any) -> None:
        # Populate legacy 'error' field if not explicitly supplied
        if self.error is None:
            self.error = self.code
