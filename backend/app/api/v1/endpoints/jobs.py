from datetime import datetime, timezone
from uuid import UUID, uuid4
from fastapi import APIRouter, HTTPException, status
from app.core.logging import logger
from app.engines.adapters.baseline_engine import BaselinePdfEngine
from app.schemas.error import ErrorResponse
from app.schemas.job import (
    JobErrorDetail,
    JobRequest,
    JobResponse,
    JobStatus,
)

router = APIRouter()
baseline_engine = BaselinePdfEngine()

# In-memory job registry for Phase 1 contract demonstration without durable DB requirements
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
async def create_job(request: JobRequest) -> JobResponse:
    """Submit a PDF processing job.

    In Phase 1, valid requests are recorded in pending status.
    Real processing execution will be integrated upon engine selection in Phase 2.
    """
    logger.info("Received job submission for tool: %s with %d files", request.toolId, len(request.files))

    job_id = uuid4()
    job = JobResponse(
        jobId=job_id,
        toolId=request.toolId,
        status=JobStatus.PENDING,
        progressPercent=0,
        createdAt=datetime.now(timezone.utc),
    )

    # Check if tool is supported by active engine
    if not baseline_engine.supports_tool(request.toolId):
        # We accept the job specification into pending state, but flag that the engine is under evaluation
        job.error = JobErrorDetail(
            code="ENGINE_UNDER_EVALUATION",
            message=f"Tool '{request.toolId}' is valid but underlying processing engine is under Phase 1 evaluation.",
            details={"candidateEngines": ["pikepdf", "qpdf", "PDFium"]},
        )

    _job_store[job_id] = job
    return job


@router.get(
    "/jobs/{job_id}",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_job(job_id: UUID) -> JobResponse:
    """Retrieve the current state of a processing job by ID."""
    if job_id not in _job_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID '{job_id}' was not found.",
        )
    return _job_store[job_id]


@router.post(
    "/jobs/{job_id}/cancel",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
)
async def cancel_job(job_id: UUID) -> JobResponse:
    """Cancel an active or queued job and purge intermediate files."""
    if job_id not in _job_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with ID '{job_id}' was not found.",
        )

    job = _job_store[job_id]
    job.status = JobStatus.CANCELLED
    job.completedAt = datetime.now(timezone.utc)
    logger.info("Cancelled job ID: %s", job_id)
    return job
