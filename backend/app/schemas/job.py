from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID
from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobFileDescriptor(BaseModel):
    fileId: UUID
    filename: str
    sizeBytes: int | None = Field(default=None, ge=0)
    contentType: str | None = "application/pdf"


class JobRequest(BaseModel):
    toolId: str = Field(..., pattern=r"^[a-z0-9-]+$")
    parameters: dict[str, Any] = Field(default_factory=dict)
    files: list[JobFileDescriptor] = Field(..., min_length=1)


class JobResult(BaseModel):
    outputFileId: UUID
    filename: str
    sizeBytes: int
    downloadUrl: str
    mimeType: str | None = "application/pdf"
    metadata: dict[str, Any] = Field(default_factory=dict)


class JobErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class JobResponse(BaseModel):
    jobId: UUID
    toolId: str
    status: JobStatus
    progressPercent: int = Field(default=0, ge=0, le=100)
    createdAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completedAt: datetime | None = None
    result: JobResult | None = None
    error: JobErrorDetail | None = None
