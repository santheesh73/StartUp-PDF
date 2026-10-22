from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class FileUploadResponse(BaseModel):
    """Metadata response confirming successful private intake of an uploaded file."""

    fileId: UUID = Field(..., description="Server-generated unique file tracking token")
    filename: str = Field(..., min_length=1, description="Sanitized client filename")
    sizeBytes: int = Field(..., ge=1, description="File size in bytes")
    contentType: str = Field(default="application/pdf", description="Verified MIME content type")
    expiresAt: datetime = Field(
        ...,
        description="Timestamp when file expires under retention policy",
    )
    uploadedAt: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of successful intake",
    )
