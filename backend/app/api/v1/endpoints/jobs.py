from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status

from app.api.deps import (
    enforce_resource_ownership,
    get_job_repository,
    get_job_service,
    get_optional_user,
    get_rate_limiter,
    get_storage,
)
from app.core.config import settings
from app.core.logging import logger
from app.core.rate_limiter import RateLimiter, client_rate_key
from app.db.job_repository import JobRepository
from app.schemas.error import ErrorResponse
from app.schemas.job import (
    JobRequest,
    JobResponse,
    JobResultResponse,
    JobStatus,
)
from app.services.job_service import JobService
from app.storage.interface import FileStorage

router = APIRouter()
job_service = get_job_service()

# Backward compatibility alias for existing test imports
_job_store = job_service.job_store


@router.post(
    "/jobs",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Submit PDF processing job",
    description=(
        "Enqueue an asynchronous PDF processing job for validated tool and file references."
    ),
)
async def create_job(
    request_body: JobRequest,
    http_request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
    service: JobService = Depends(get_job_service),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> JobResponse:
    """Submit an asynchronous PDF processing job."""
    caller_id = str(current_user["sub"]) if current_user and "sub" in current_user else None
    limiter.check(
        client_rate_key(http_request, "jobs", caller_id),
        settings.RATE_LIMIT_JOBS_PER_MIN,
    )
    for file_desc in request_body.files:
        enforce_resource_ownership(repo.get_file_owner(file_desc.fileId), current_user)

    correlation_id = x_correlation_id or request_body.correlationId
    effective_idempotency_key = idempotency_key or request_body.idempotencyKey

    logger.info(
        "Received job submission for tool: %s with %d files (correlation: %s, idempotency: %s)",
        request_body.toolId,
        len(request_body.files),
        correlation_id,
        effective_idempotency_key,
    )

    return service.create_job(
        request=request_body,
        idempotency_key=effective_idempotency_key,
        correlation_id=correlation_id,
        owner_id=caller_id,
    )


@router.get(
    "/jobs/{job_id}",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get job status",
    description=(
        "Retrieve the current lifecycle state, progress percentage, "
        "and timestamps of a processing job."
    ),
)
async def get_job(
    job_id: UUID,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
    service: JobService = Depends(get_job_service),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> JobResponse:
    """Retrieve the current state of a processing job by ID."""
    job, owner_id = service.get_job_with_owner(job_id)
    enforce_resource_ownership(owner_id, current_user)
    return job


@router.get(
    "/jobs/{job_id}/result",
    response_model=JobResultResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Retrieve job result metadata",
    description="Retrieve output artifact metadata and download URL for a succeeded job.",
)
async def get_job_result(
    job_id: UUID,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
    service: JobService = Depends(get_job_service),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> JobResultResponse:
    """Retrieve the output artifact retrieval info of a succeeded job."""
    job, owner_id = service.get_job_with_owner(job_id)
    enforce_resource_ownership(owner_id, current_user)

    if job.status not in (JobStatus.SUCCEEDED, JobStatus.COMPLETED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "CONFLICT",
                "message": f"Job '{job_id}' has not succeeded (current status: '{job.status}').",
                "details": {"currentStatus": job.status},
            },
        )

    if not job.result:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "INTERNAL_SERVER_ERROR",
                "message": (
                    f"Job '{job_id}' is marked succeeded but output artifact descriptor is missing."
                ),
            },
        )

    return JobResultResponse(
        jobId=job.jobId,
        status=job.status,
        result=job.result,
    )


@router.get(
    "/jobs/{job_id}/download",
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Binary PDF document stream",
        },
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Download processed output artifact",
    description="Stream the processed PDF document with Content-Disposition attachment header.",
)
async def download_job_result(
    job_id: UUID,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
    service: JobService = Depends(get_job_service),
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> Response:
    """Download the output document artifact of a completed job or direct output file."""
    try:
        job, owner_id = service.get_job_with_owner(job_id)
        enforce_resource_ownership(owner_id, current_user)
    except HTTPException as exc:
        if exc.status_code != status.HTTP_404_NOT_FOUND:
            raise
        # Support direct outputFileId downloads emitted by synchronous Phase 11-13 endpoints
        enforce_resource_ownership(repo.get_file_owner(job_id), current_user)
        direct_meta = storage.get_metadata(job_id)
        if direct_meta and direct_meta.category == "output":
            try:
                direct_content = storage.read_bytes(job_id)
            except FileNotFoundError:
                raise exc from None
            direct_headers = {
                "Content-Disposition": f'attachment; filename="{direct_meta.filename}"',
                "Content-Type": direct_meta.content_type or "application/pdf",
                "Content-Length": str(len(direct_content)),
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
            }
            return Response(
                content=direct_content,
                media_type=direct_meta.content_type or "application/pdf",
                headers=direct_headers,
            )
        raise

    if job.status not in (JobStatus.SUCCEEDED, JobStatus.COMPLETED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "CONFLICT",
                "message": f"Job '{job_id}' is not ready for download (status: '{job.status}').",
            },
        )

    if not job.result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "RESOURCE_NOT_FOUND",
                "message": f"Output artifact for job '{job_id}' is not available.",
            },
        )

    meta = storage.get_metadata(job.result.outputFileId)
    if not meta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "RESULT_EXPIRED",
                "message": (
                    "The requested output artifact has expired under the retention policy "
                    "and was purged."
                ),
            },
        )

    try:
        content = storage.read_bytes(job.result.outputFileId)
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "RESULT_NOT_FOUND",
                "message": "Output file was not found in storage repository.",
            },
        ) from None

    headers = {
        "Content-Disposition": f'attachment; filename="{job.result.filename}"',
        "Content-Type": job.result.mimeType or "application/pdf",
        "Content-Length": str(len(content)),
        "X-Content-Type-Options": "nosniff",
    }

    logger.info(
        "Serving download for job %s (%s, %d bytes)",
        job_id,
        job.result.filename,
        len(content),
    )
    return Response(content=content, media_type="application/pdf", headers=headers)


@router.post(
    "/jobs/{job_id}/cancel",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Cancel ongoing job",
    description="Abort a queued or executing job and release intermediate processing resources.",
)
async def cancel_job(
    job_id: UUID,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
    service: JobService = Depends(get_job_service),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> JobResponse:
    """Cancel an ongoing job and return updated status."""
    _, owner_id = service.get_job_with_owner(job_id)
    enforce_resource_ownership(owner_id, current_user)
    return service.cancel_job(job_id, correlation_id=x_correlation_id)
