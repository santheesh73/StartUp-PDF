from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, status

from app.core.logging import logger
from app.engines.adapters.baseline_engine import BaselinePdfEngine
from app.schemas.error import ErrorResponse
from app.schemas.job import (
    JobErrorDetail,
    JobRequest,
    JobResponse,
    JobResultResponse,
    JobStatus,
)

router = APIRouter()
baseline_engine = BaselinePdfEngine()

# In-memory job registry for demonstration and testing without external database
_job_store: dict[UUID, JobResponse] = {}


@router.post(
    "/jobs",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def create_job(
    request: JobRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
) -> JobResponse:
    """Submit an asynchronous PDF processing job."""
    correlation_id = x_correlation_id or request.correlationId
    effective_idempotency_key = idempotency_key or request.idempotencyKey

    logger.info(
        "Received job submission for tool: %s with %d files (correlation: %s, idempotency: %s)",
        request.toolId,
        len(request.files),
        correlation_id,
        effective_idempotency_key,
    )

    job_id = uuid4()
    job = JobResponse(
        jobId=job_id,
        toolId=request.toolId,
        status=JobStatus.QUEUED,
        progressPercent=0,
        createdAt=datetime.now(UTC),
    )

    # Check if tool is supported by active engine
    if not baseline_engine.supports_tool(request.toolId):
        job.error = JobErrorDetail(
            code="ENGINE_UNDER_EVALUATION",
            message=(
                f"Tool '{request.toolId}' is valid but underlying processing engine "
                "is under evaluation."
            ),
            details={"candidateEngines": ["pikepdf", "qpdf", "PDFium"]},
            retryable=False,
            correlationId=correlation_id,
        )

    _job_store[job_id] = job
    return job


@router.get(
    "/jobs/{job_id}",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_job(
    job_id: UUID,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
) -> JobResponse:
    """Retrieve the current state of a processing job by ID."""
    if job_id not in _job_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID '{job_id}' was not found.",
        )
    return _job_store[job_id]


@router.get(
    "/jobs/{job_id}/result",
    response_model=JobResultResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
async def get_job_result(
    job_id: UUID,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
) -> JobResultResponse:
    """Retrieve the output artifact retrieval info of a succeeded job."""
    if job_id not in _job_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID '{job_id}' was not found.",
        )

    job = _job_store[job_id]

    if job.status not in (JobStatus.SUCCEEDED, JobStatus.COMPLETED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Job '{job_id}' has not succeeded (current status: '{job.status}').",
        )

    if not job.result:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Job '{job_id}' is marked succeeded but output artifact is missing.",
        )

    return JobResultResponse(
        jobId=job.jobId,
        status=job.status,
        result=job.result,
    )


@router.post(
    "/jobs/{job_id}/cancel",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
)
async def cancel_job(
    job_id: UUID,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
) -> JobResponse:
    """Cancel an ongoing job and return updated status."""
    if job_id not in _job_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID '{job_id}' was not found.",
        )

    job = _job_store[job_id]

    terminal_states = {
        JobStatus.SUCCEEDED,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
        JobStatus.EXPIRED,
        JobStatus.COMPLETED,
    }

    if job.status in terminal_states:
        logger.info(
            "Job %s is already in terminal state %s; cancel acknowledged without modification",
            job_id,
            job.status,
        )
        return job

    job.status = JobStatus.CANCELLED
    job.completedAt = datetime.now(UTC)
    logger.info("Cancelled job ID: %s", job_id)
    return job
