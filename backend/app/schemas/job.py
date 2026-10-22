from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class JobStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    # Backward compatibility aliases
    PENDING = "pending"
    COMPLETED = "completed"


class JobFileDescriptor(BaseModel):
    fileId: UUID = Field(..., description="Uploaded file identifier")
    filename: str = Field(..., min_length=1, description="Original filename without path")
    sizeBytes: int | None = Field(default=None, ge=0, description="File size in bytes")
    contentType: str | None = Field(default="application/pdf", description="MIME content type")


class JobRequest(BaseModel):
    toolId: str = Field(
        ..., pattern=r"^[a-z0-9-]+$", description="Canonical tool identifier"
    )
    parameters: dict[str, Any] = Field(
        default_factory=dict, description="Validated tool parameters"
    )
    files: list[JobFileDescriptor] = Field(
        ..., min_length=1, description="Referenced input files"
    )
    idempotencyKey: str | None = Field(
        default=None, description="Optional client idempotency token"
    )
    correlationId: str | None = Field(
        default=None, description="Request correlation tracing token"
    )


class JobResult(BaseModel):
    outputFileId: UUID = Field(..., description="Processed artifact identifier")
    filename: str = Field(..., min_length=1, description="Resulting document filename")
    sizeBytes: int = Field(..., ge=0, description="Output size in bytes")
    downloadUrl: str = Field(..., description="Time-limited authorized retrieval URL")
    mimeType: str | None = Field(
        default="application/pdf", description="MIME type of output artifact"
    )
    expiresAt: datetime | None = Field(
        default=None, description="Expiration timestamp for retention policy"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Operation summary metadata"
    )


class JobErrorDetail(BaseModel):
    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Safe human-readable explanation")
    details: dict[str, Any] = Field(default_factory=dict, description="Contextual error details")
    retryable: bool = Field(
        default=False, description="Whether the operation can be safely retried"
    )
    correlationId: str | None = Field(default=None, description="Correlation identifier")


class JobResponse(BaseModel):
    jobId: UUID = Field(..., description="Unique job tracking ID")
    toolId: str = Field(..., description="Tool ID being executed")
    status: JobStatus = Field(..., description="Current job lifecycle status")
    progressPercent: int = Field(default=0, ge=0, le=100, description="Job progress percentage")
    createdAt: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of job submission",
    )
    completedAt: datetime | None = Field(default=None, description="Terminal state timestamp")
    result: JobResult | None = Field(
        default=None, description="Output artifact details if succeeded"
    )
    error: JobErrorDetail | None = Field(default=None, description="Error detail if failed")


class JobResultResponse(BaseModel):
    jobId: UUID = Field(..., description="Job identifier")
    status: JobStatus = Field(..., description="Job status (succeeded or completed)")
    result: JobResult = Field(..., description="Output artifact retrieval info")
