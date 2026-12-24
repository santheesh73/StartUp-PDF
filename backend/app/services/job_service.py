"""Creates, reads and cancels jobs. Only `app.worker` runs them."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import HTTPException, status

from app.core.catalog import server_status
from app.core.config import settings
from app.core.logging import logger
from app.db.job_repository import IdempotencyConflict, JobRepository
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.intelligence.ai_provider import AI_TOOLS, check_request
from app.engines.interfaces.engine import BackendPdfEngine
from app.schemas.job import JobRequest, JobResponse, JobStatus
from app.storage.interface import FileStorage
from app.storage.local_storage import LocalStorage


def _error(code: int, name: str, message: str, **details: object) -> HTTPException:
    return HTTPException(
        status_code=code, detail={"code": name, "message": message, "details": details}
    )


class JobService:
    def __init__(
        self,
        storage: FileStorage | None = None,
        engine: BackendPdfEngine | None = None,
        repository: JobRepository | None = None,
    ) -> None:
        self.storage: FileStorage = storage or LocalStorage()
        self.engine: BackendPdfEngine = engine or StandardPdfEngine()
        self.repo: JobRepository = repository or JobRepository()

    def create_job(
        self,
        request: JobRequest,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
        owner_id: str | None = None,
    ) -> JobResponse:
        """Check a request and save it for a worker."""
        if request.toolId in AI_TOOLS:
            check_request(request.parameters)
        self._require_available_tool(request.toolId)
        if len(request.files) > settings.MAX_FILES_PER_JOB:
            raise _error(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "TOO_MANY_FILES",
                f"Job exceeds maximum allowed input files ({settings.MAX_FILES_PER_JOB}).",
                fileCount=len(request.files),
            )
        for file in request.files:
            if not self.storage.get_metadata(file.fileId):
                raise _error(
                    status.HTTP_400_BAD_REQUEST, "INVALID_FILE_REFERENCE",
                    f"Referenced file ID '{file.fileId}' was not found in storage or has expired. "
                    "Files must be uploaded via /api/v1/files/upload before job creation.",
                    fileId=str(file.fileId),
                )
        if correlation_id:
            request = request.model_copy(update={"correlationId": correlation_id})
        job = JobResponse(
            jobId=uuid4(), toolId=request.toolId, status=JobStatus.QUEUED, progressPercent=0,
            createdAt=datetime.now(UTC),
        )
        try:
            stored = self.repo.create_job(
                job, request, owner_id, idempotency_key or request.idempotencyKey
            )
        except IdempotencyConflict:
            raise _error(
                status.HTTP_409_CONFLICT, "IDEMPOTENCY_CONFLICT",
                "This idempotency key was already used for a different request.",
            ) from None
        logger.info("Saved job %s for tool %s", stored.jobId, request.toolId)
        return stored

    def _require_available_tool(self, tool_id: str) -> None:
        supported = self.engine.supports_tool(tool_id)
        available = server_status(tool_id) == "available" or (
            settings.ALLOW_UNVERIFIED_TOOLS and server_status(tool_id) is not None
        )
        if not (supported and available):
            raise _error(
                422, "TOOL_NOT_AVAILABLE",
                f"The tool '{tool_id}' is not available on this server.", toolId=tool_id,
            )

    def get_job_with_owner(self, job_id: UUID) -> tuple[JobResponse, str | None]:
        found = self.repo.get_job(job_id)
        if not found:
            raise _error(
                status.HTTP_404_NOT_FOUND, "RESOURCE_NOT_FOUND",
                f"Job with ID '{job_id}' was not found.",
            )
        job, owner_id = found
        expires = job.result.expiresAt if job.result else None
        if job.status == JobStatus.SUCCEEDED and expires and datetime.now(UTC) > expires:
            self.repo.expire(job_id)
            job.status = JobStatus.EXPIRED
        return job, owner_id

    def get_job(self, job_id: UUID) -> JobResponse:
        return self.get_job_with_owner(job_id)[0]

    def cancel_job(self, job_id: UUID, correlation_id: str | None = None) -> JobResponse:
        """Cancel a job. A job that has already ended keeps its state."""
        if self.repo.cancel(job_id):
            logger.info("Cancelled job %s", job_id)
        return self.get_job(job_id)
