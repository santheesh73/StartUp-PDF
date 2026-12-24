"""Job Orchestration and Worker Service.

Manages the lifecycle, queuing, persistent SQLite WAL storage, multi-worker
atomic claiming, cancellation, retention expiration, and idempotency tracking.
"""

import asyncio
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, status

from app.core.catalog import server_status
from app.core.config import settings
from app.core.logging import logger
from app.db.job_repository import JobRepository
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.conversion.manager import conversion_manager
from app.engines.interfaces.engine import BackendPdfEngine
from app.engines.pdf.document import ToolError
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

OUTPUT_TYPES = {"pdf": "application/pdf", "zip": "application/zip", "jpg": "image/jpeg"}


class JobService:
    """Central processing job coordinator and persistent multi-worker dispatcher."""

    def __init__(
        self,
        storage: FileStorage | None = None,
        engine: BackendPdfEngine | None = None,
        repository: JobRepository | None = None,
    ) -> None:
        self.storage: FileStorage = storage or LocalStorage()
        self.engine: BackendPdfEngine = engine or StandardPdfEngine()
        self.repo: JobRepository = repository or JobRepository()
        self._job_store: dict[UUID, JobResponse] = {}
        self._job_requests: dict[UUID, JobRequest] = {}
        self._idempotency_store: dict[tuple[str, str], UUID] = {}
        self._running_tasks: dict[UUID, asyncio.Task[None]] = {}
        self._semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_JOBS)

    @property
    def job_store(self) -> dict[UUID, JobResponse]:
        """Direct access to in-memory job cache for testing and inspection."""
        return self._job_store

    def create_job(
        self,
        request: JobRequest,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
        owner_id: str | None = None,
        enqueue_local_task: bool = True,
    ) -> JobResponse:
        """Submit a PDF processing job with idempotency, persistence, and validation."""
        effective_idempotency_key = idempotency_key or request.idempotencyKey
        effective_correlation_id = correlation_id or request.correlationId

        # 1. Check owner-scoped, non-expired idempotency state in persistent repository
        if effective_idempotency_key:
            persisted_idem = self.repo.get_job_by_idempotency_key(
                effective_idempotency_key, owner_id=owner_id
            )
            if persisted_idem is not None:
                self._job_store[persisted_idem.jobId] = persisted_idem
                self._idempotency_store[(owner_id or "", effective_idempotency_key)] = (
                    persisted_idem.jobId
                )
                return persisted_idem

        # 2. Refuse tools that are not proven to work here. No job is stored.
        self._require_available_tool(request.toolId)

        # 3. Check maximum input files constraint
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

        self._job_store[job_id] = job
        self._job_requests[job_id] = request
        if effective_idempotency_key:
            self._idempotency_store[(owner_id or "", effective_idempotency_key)] = job_id

        self.repo.save_job(
            job=job,
            request=request,
            owner_id=owner_id,
            idempotency_key=effective_idempotency_key,
        )

        if enqueue_local_task:
            task = asyncio.create_task(
                self._execute_job(job_id=job_id, correlation_id=effective_correlation_id)
            )
            self._running_tasks[job_id] = task
        logger.info("Enqueued job %s for tool %s", job_id, request.toolId)

        return job

    def _require_available_tool(self, tool_id: str) -> None:
        supported = self.engine.supports_tool(tool_id) or conversion_manager.supports_tool(tool_id)
        available = server_status(tool_id) == "available" or (
            settings.ALLOW_UNVERIFIED_TOOLS and server_status(tool_id) is not None
        )
        if not (supported and available):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "TOOL_NOT_AVAILABLE",
                    "message": f"The tool '{tool_id}' is not available on this server.",
                    "details": {"toolId": tool_id},
                },
            )

    async def run_worker_once(self, worker_id: str | None = None) -> bool:
        """Claim and execute one queued job from persistent storage (multi-worker safe)."""
        effective_worker = worker_id or f"worker-{os.getpid()}"
        claimed = self.repo.claim_next_queued_job(
            worker_id=effective_worker,
            stale_seconds=max(60, settings.PROCESSING_TIMEOUT_SECONDS * 2),
        )
        if not claimed:
            return False
        job, request = claimed
        self._job_store[job.jobId] = job
        self._job_requests[job.jobId] = request
        await self._execute_claimed_job(job, request, effective_worker)
        return True

    async def _execute_job(self, job_id: UUID, correlation_id: str | None) -> None:
        """In-process worker execution with concurrency semaphore."""
        async with self._semaphore:
            job = self._job_store.get(job_id)
            request = self._job_requests.get(job_id)
            if not job or not request:
                return
            if job.status == JobStatus.CANCELLED:
                return
            validate_transition(job.status, JobStatus.PROCESSING)
            job.status = JobStatus.PROCESSING
            job.progressPercent = 10
            self.repo.update_job(job, worker_id=f"api-{os.getpid()}", started_at=datetime.now(UTC))
            await self._execute_claimed_job(
                job, request, f"api-{os.getpid()}", request.correlationId
            )

    async def _execute_claimed_job(
        self,
        job: JobResponse,
        request: JobRequest,
        worker_id: str,
        correlation_id: str | None = None,
    ) -> None:
        job_id = job.jobId
        correlation_id = correlation_id or request.correlationId
        scratch_path: Path | None = None
        try:
            input_paths: list[str] = []
            for file_desc in request.files:
                path = self.storage.get_file_path(file_desc.fileId)
                if not path or not path.is_file():
                    raise FileNotFoundError(
                        f"Input file {file_desc.fileId} is missing on disk."
                    )
                input_paths.append(str(path))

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
            }
            target_ext, target_mime = tool_output_specs.get(
                request.toolId, (".pdf", "application/pdf")
            )

            scratch_path = self.storage.create_intermediate_path(
                prefix=f"job_{job_id}", suffix=target_ext
            )
            assert scratch_path is not None

            job.progressPercent = 40
            self.repo.update_job(job, worker_id=worker_id)

            timeout_sec = settings.PROCESSING_TIMEOUT_SECONDS
            async with asyncio.timeout(timeout_sec):
                if conversion_manager.supports_tool(request.toolId):
                    conv_res = await conversion_manager.execute_conversion(
                        tool_id=request.toolId,
                        input_paths=[Path(p) for p in input_paths],
                        output_path=scratch_path,
                        parameters=request.parameters,
                    )
                    op_metadata: dict[str, object] = {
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

            produced = str(op_metadata.get("outputFormat", "")).lower().lstrip(".")
            if produced in OUTPUT_TYPES:
                target_ext, target_mime = f".{produced}", OUTPUT_TYPES[produced]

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

            # Record ownership of output artifact matching job owner
            persisted = self.repo.get_job(job_id)
            owner_id = persisted[2] if persisted else None
            self.repo.record_file_owner(output_file_id, owner_id, "output")

            validate_transition(job.status, JobStatus.SUCCEEDED)
            job.status = JobStatus.SUCCEEDED
            job.progressPercent = 100
            job.completedAt = datetime.now(UTC)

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
            self.repo.update_job(job, worker_id=worker_id)
            logger.info(
                "Job %s SUCCEEDED (output: %s, %d bytes)",
                job_id,
                output_file_id,
                len(output_bytes),
            )

        except TimeoutError:
            logger.error("Job %s timed out after %ds", job_id, settings.PROCESSING_TIMEOUT_SECONDS)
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
                self.repo.update_job(job, worker_id=worker_id)

        except asyncio.CancelledError:
            if not is_terminal_state(job.status):
                job.status = JobStatus.CANCELLED
                job.completedAt = datetime.now(UTC)
                self.repo.update_job(job, worker_id=worker_id)

        except ToolError as err:
            logger.info("Job %s failed: %s", job_id, err.code)
            if not is_terminal_state(job.status):
                job.status = JobStatus.FAILED
                job.completedAt = datetime.now(UTC)
                job.error = JobErrorDetail(
                    code=err.code, message=str(err), details=err.details or {},
                    retryable=False, correlationId=correlation_id,
                )
                self.repo.update_job(job, worker_id=worker_id)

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
                self.repo.update_job(job, worker_id=worker_id)

        finally:
            if scratch_path:
                self.storage.cleanup_intermediate(scratch_path)
            self._running_tasks.pop(job_id, None)

    def get_job_with_owner(self, job_id: UUID) -> tuple[JobResponse, str | None]:
        """Retrieve job status (checking memory cache or persistent DB) and its owner."""
        persisted = self.repo.get_job(job_id)
        if job_id in self._job_store:
            job = self._job_store[job_id]
            owner_id = persisted[2] if persisted is not None else None
        elif persisted is not None:
            job, req, owner_id = persisted
            self._job_store[job_id] = job
            self._job_requests[job_id] = req
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "RESOURCE_NOT_FOUND",
                    "message": f"Job with ID '{job_id}' was not found.",
                },
            )

        if job.status == JobStatus.SUCCEEDED and job.result and job.result.expiresAt:
            if datetime.now(UTC) > job.result.expiresAt:
                validate_transition(job.status, JobStatus.EXPIRED)
                job.status = JobStatus.EXPIRED
                self.repo.update_job(job)

        return job, owner_id

    def get_job(self, job_id: UUID) -> JobResponse:
        job, _ = self.get_job_with_owner(job_id)
        return job

    def cancel_job(self, job_id: UUID, correlation_id: str | None = None) -> JobResponse:
        """Cancel an ongoing job and persist terminal status."""
        job, _ = self.get_job_with_owner(job_id)
        if is_terminal_state(job.status):
            return job

        validate_transition(job.status, JobStatus.CANCELLED)
        job.status = JobStatus.CANCELLED
        job.completedAt = datetime.now(UTC)
        self.repo.update_job(job)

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
                        self.repo.update_job(job)
                        purged += 1
                    except Exception:
                        pass
        purged += self.repo.purge_expired_jobs()
        purged += self.storage.purge_expired()
        return purged
