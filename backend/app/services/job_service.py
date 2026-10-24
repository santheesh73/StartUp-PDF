"""Job Orchestration and Worker Service.

Manages the lifecycle, queuing, background asynchronous execution, cancellation,
retention expiration, and idempotency tracking of PDF processing jobs.
"""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.logging import logger
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.conversion.manager import conversion_manager
from app.engines.interfaces.engine import BackendPdfEngine
from app.schemas.job import (
    JobErrorDetail,
    JobRequest,
    JobResponse,
    JobResult,
    JobStatus,
)
from app.services.job_state import (
    is_terminal_state,
    validate_transition,
)
from app.storage.interface import FileStorage
from app.storage.local_storage import LocalStorage


class JobService:
    """Central processing job coordinator and asynchronous worker pool."""

    def __init__(
        self,
        storage: FileStorage | None = None,
        engine: BackendPdfEngine | None = None,
    ) -> None:
        self.storage: FileStorage = storage or LocalStorage()
        self.engine: BackendPdfEngine = engine or StandardPdfEngine()
        self._job_store: dict[UUID, JobResponse] = {}
        self._job_requests: dict[UUID, JobRequest] = {}
        self._idempotency_store: dict[str, UUID] = {}
        self._running_tasks: dict[UUID, asyncio.Task[None]] = {}
        self._semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_JOBS)

    @property
    def job_store(self) -> dict[UUID, JobResponse]:
        """Direct access to job store for testing and inspection."""
        return self._job_store

    def create_job(
        self,
        request: JobRequest,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
    ) -> JobResponse:
        """Submit a PDF processing job with idempotency and engine capability validation."""
        effective_idempotency_key = idempotency_key or request.idempotencyKey
        effective_correlation_id = correlation_id or request.correlationId

        # 1. Check idempotency cache
        if effective_idempotency_key and effective_idempotency_key in self._idempotency_store:
            existing_id = self._idempotency_store[effective_idempotency_key]
            if existing_id in self._job_store:
                logger.info(
                    "Returning idempotent cached job %s for key '%s'",
                    existing_id,
                    effective_idempotency_key,
                )
                return self._job_store[existing_id]

        # 2. Check maximum input files constraint
        if len(request.files) > settings.MAX_FILES_PER_JOB:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={
                    "code": "TOO_MANY_FILES",
                    "message": (
                        f"Job exceeds maximum allowed input files ({settings.MAX_FILES_PER_JOB})."
                    ),
                    "details": {"fileCount": len(request.files)},
                },
            )

        job_id = uuid4()
        now = datetime.now(UTC)

        job = JobResponse(
            jobId=job_id,
            toolId=request.toolId,
            status=JobStatus.QUEUED,
            progressPercent=0,
            createdAt=now,
        )

        # 3. Check if tool is supported by the active engine or conversion manager
        is_supported = (
            self.engine.supports_tool(request.toolId)
            or conversion_manager.supports_tool(request.toolId)
        )
        if is_supported:
            # Verify that referenced files exist in storage
            for file_desc in request.files:
                meta = self.storage.get_metadata(file_desc.fileId)
                if not meta:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail={
                            "code": "INVALID_FILE_REFERENCE",
                            "message": (
                                f"Referenced file ID '{file_desc.fileId}' was not found "
                                "in storage or has expired. Files must be uploaded via "
                                "/api/v1/files/upload before job creation."
                            ),
                            "details": {"fileId": str(file_desc.fileId)},
                        },
                    )

            # Enqueue asynchronous execution
            self._job_store[job_id] = job
            self._job_requests[job_id] = request
            if effective_idempotency_key:
                self._idempotency_store[effective_idempotency_key] = job_id

            task = asyncio.create_task(
                self._execute_job(job_id=job_id, correlation_id=effective_correlation_id)
            )
            self._running_tasks[job_id] = task
            logger.info("Enqueued job %s for tool %s", job_id, request.toolId)
        else:
            # Honest reporting: engine not yet wired for this specific tool
            job.error = JobErrorDetail(
                code="ENGINE_UNDER_EVALUATION",
                message=(
                    f"Tool '{request.toolId}' is valid but underlying processing engine "
                    "is under evaluation."
                ),
                details={"candidateEngines": ["pikepdf", "qpdf", "PDFium"]},
                retryable=False,
                correlationId=effective_correlation_id,
            )
            self._job_store[job_id] = job
            self._job_requests[job_id] = request
            if effective_idempotency_key:
                self._idempotency_store[effective_idempotency_key] = job_id

        return job

    async def _execute_job(self, job_id: UUID, correlation_id: str | None) -> None:
        """Asynchronous worker executing transformation with resource boundaries."""
        async with self._semaphore:
            job = self._job_store.get(job_id)
            request = self._job_requests.get(job_id)
            if not job or not request:
                return

            if job.status == JobStatus.CANCELLED:
                logger.info("Job %s was cancelled before worker pickup.", job_id)
                return

            # Transition: queued -> processing
            validate_transition(job.status, JobStatus.PROCESSING)
            job.status = JobStatus.PROCESSING
            job.progressPercent = 10

            scratch_path: Path | None = None
            try:
                # 1. Resolve input file paths
                input_paths: list[str] = []
                for file_desc in request.files:
                    path = self.storage.get_file_path(file_desc.fileId)
                    if not path or not path.is_file():
                        raise FileNotFoundError(
                            f"Input file {file_desc.fileId} is missing on disk."
                        )
                    input_paths.append(str(path))

                # 2. Determine target format and allocate scratch output path
                docx_mime = (
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                )
                xlsx_mime = (
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
                pptx_mime = (
                    "application/vnd.openxmlformats-officedocument.presentationml.presentation"
                )
                tool_output_specs: dict[str, tuple[str, str]] = {
                    "pdf-to-word": (".docx", docx_mime),
                    "pdf-to-excel": (".xlsx", xlsx_mime),
                    "pdf-to-powerpoint": (".pptx", pptx_mime),
                    "pdf-to-markdown": (".md", "text/markdown; charset=utf-8"),
                    "pdf-to-jpg": (".jpg", "image/jpeg"),
                    "word-to-pdf": (".pdf", "application/pdf"),
                    "powerpoint-to-pdf": (".pdf", "application/pdf"),
                    "excel-to-pdf": (".pdf", "application/pdf"),
                    "html-to-pdf": (".pdf", "application/pdf"),
                    "jpg-to-pdf": (".pdf", "application/pdf"),
                    "pdf-to-pdfa": (".pdf", "application/pdf"),
                }
                target_ext, target_mime = tool_output_specs.get(
                    request.toolId, (".pdf", "application/pdf")
                )

                scratch_path = self.storage.create_intermediate_path(
                    prefix=f"job_{job_id}", suffix=target_ext
                )
                assert scratch_path is not None, "Intermediate scratch path must be allocated"

                job.progressPercent = 40

                # 3. Execute engine transformation within timeout boundary
                timeout_sec = settings.PROCESSING_TIMEOUT_SECONDS
                async with asyncio.timeout(timeout_sec):
                    if conversion_manager.supports_tool(request.toolId):
                        conv_res = await conversion_manager.execute_conversion(
                            tool_id=request.toolId,
                            input_paths=[Path(p) for p in input_paths],
                            output_path=scratch_path,
                            parameters=request.parameters,
                        )
                        op_metadata = {
                            "toolId": request.toolId,
                            "outputFormat": conv_res.output_format,
                            "pageCount": conv_res.page_count,
                            "warnings": conv_res.warnings,
                            "metadata": conv_res.metadata,
                            "fidelityCapabilities": conv_res.fidelity_capabilities,
                        }
                    else:
                        op_metadata = await self.engine.process_job(
                            tool_id=request.toolId,
                            input_paths=input_paths,
                            output_path=str(scratch_path),
                            parameters=request.parameters,
                        )

                job.progressPercent = 85

                # 4. Save validated output artifact into storage
                output_bytes = scratch_path.read_bytes()
                output_file_id = uuid4()
                orig_name = request.files[0].filename if request.files else f"output{target_ext}"
                stem = Path(orig_name).stem
                output_filename = f"{stem}_processed{target_ext}"

                out_meta = self.storage.save_output(
                    file_id=output_file_id,
                    filename=output_filename,
                    content=output_bytes,
                    content_type=target_mime,
                    ttl_minutes=settings.FILE_RETENTION_MINUTES,
                )

                # 5. Transition: processing -> succeeded
                validate_transition(job.status, JobStatus.SUCCEEDED)
                job.status = JobStatus.SUCCEEDED
                job.progressPercent = 100
                job.completedAt = datetime.now(UTC)

                # Output download URL points to safe download route
                download_url = f"{settings.API_V1_STR}/jobs/{job_id}/download"
                job.result = JobResult(
                    outputFileId=output_file_id,
                    filename=output_filename,
                    sizeBytes=len(output_bytes),
                    downloadUrl=download_url,
                    mimeType=target_mime,
                    expiresAt=out_meta.expires_at,
                    metadata=op_metadata,
                )
                logger.info(
                    "Job %s SUCCEEDED (output: %s, %d bytes)",
                    job_id,
                    output_file_id,
                    len(output_bytes),
                )

            except TimeoutError:
                logger.error(
                    "Job %s timed out after %d seconds",
                    job_id,
                    settings.PROCESSING_TIMEOUT_SECONDS,
                )
                if not is_terminal_state(job.status):
                    job.status = JobStatus.FAILED
                    job.completedAt = datetime.now(UTC)
                    job.error = JobErrorDetail(
                        code="PROCESSING_TIMEOUT",
                        message=(
                            f"Job processing timed out after "
                            f"{settings.PROCESSING_TIMEOUT_SECONDS} seconds."
                        ),
                        details={"timeoutSeconds": settings.PROCESSING_TIMEOUT_SECONDS},
                        retryable=True,
                        correlationId=correlation_id,
                    )

            except asyncio.CancelledError:
                logger.info(
                    "Job %s processing was cancelled via cooperative task cancellation",
                    job_id,
                )
                if not is_terminal_state(job.status):
                    job.status = JobStatus.CANCELLED
                    job.completedAt = datetime.now(UTC)

            except Exception as err:
                logger.exception("Job %s failed with processing exception: %s", job_id, err)
                if not is_terminal_state(job.status):
                    job.status = JobStatus.FAILED
                    job.completedAt = datetime.now(UTC)
                    job.error = JobErrorDetail(
                        code="PROCESSING_FAILED",
                        message=f"Processing failed: {err}",
                        details={"errorType": type(err).__name__},
                        retryable=False,
                        correlationId=correlation_id,
                    )

            finally:
                # Guaranteed scratch cleanup
                if scratch_path:
                    self.storage.cleanup_intermediate(scratch_path)
                self._running_tasks.pop(job_id, None)

    def get_job(self, job_id: UUID) -> JobResponse:
        """Retrieve job status, checking expiration rules."""
        if job_id not in self._job_store:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "RESOURCE_NOT_FOUND",
                    "message": f"Job with ID '{job_id}' was not found.",
                },
            )

        job = self._job_store[job_id]

        # Check retention expiration
        if job.status == JobStatus.SUCCEEDED and job.result and job.result.expiresAt:
            if datetime.now(UTC) > job.result.expiresAt:
                validate_transition(job.status, JobStatus.EXPIRED)
                job.status = JobStatus.EXPIRED
                logger.info("Job %s output artifact has expired under retention policy", job_id)

        return job

    def cancel_job(self, job_id: UUID, correlation_id: str | None = None) -> JobResponse:
        """Cancel an ongoing job and return updated status."""
        if job_id not in self._job_store:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "RESOURCE_NOT_FOUND",
                    "message": f"Job with ID '{job_id}' was not found.",
                },
            )

        job = self._job_store[job_id]

        if is_terminal_state(job.status):
            logger.info(
                "Job %s is already in terminal state %s; cancel acknowledged without modification",
                job_id,
                job.status,
            )
            return job

        # Validate transition to CANCELLED
        validate_transition(job.status, JobStatus.CANCELLED)
        job.status = JobStatus.CANCELLED
        job.completedAt = datetime.now(UTC)

        # Abort background task if actively executing
        task = self._running_tasks.get(job_id)
        if task and not task.done():
            task.cancel()

        logger.info("Successfully cancelled job %s", job_id)
        return job

    def purge_expired_jobs(self) -> int:
        """Janitor routine to transition expired jobs and clean storage."""
        now = datetime.now(UTC)
        purged = 0
        for job in list(self._job_store.values()):
            if job.status == JobStatus.SUCCEEDED and job.result and job.result.expiresAt:
                if now > job.result.expiresAt:
                    try:
                        validate_transition(job.status, JobStatus.EXPIRED)
                        job.status = JobStatus.EXPIRED
                        purged += 1
                    except Exception:
                        pass
        purged += self.storage.purge_expired()
        return purged
