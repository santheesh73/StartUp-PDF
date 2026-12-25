"""Runs the jobs that the API has saved: `python -m app.worker`."""

import json
import os
import signal
import socket
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

from app.core.config import settings
from app.core.logging import logger
from app.db.job_repository import Claim, JobRepository
from app.engines.isolation import Cancelled, run_isolated, run_tool
from app.engines.pdf.document import ToolError
from app.schemas.job import JobErrorDetail, JobResult
from app.storage.interface import FileStorage
from app.storage.local_storage import LocalStorage

_OFFICE = "application/vnd.openxmlformats-officedocument."
OUTPUT_TYPES = {
    "pdf": "application/pdf",
    "zip": "application/zip",
    "jpg": "image/jpeg",
    "txt": "text/plain; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
    "docx": f"{_OFFICE}wordprocessingml.document",
    "xlsx": f"{_OFFICE}spreadsheetml.sheet",
    "pptx": f"{_OFFICE}presentationml.presentation",
}


class Worker:
    def __init__(
        self,
        storage: FileStorage | None = None,
        repository: JobRepository | None = None,
        slots: int | None = None,
        poll_seconds: float = 0.5,
    ) -> None:
        self.storage = storage or LocalStorage()
        self.repo = repository or JobRepository()
        self.slots = slots or settings.MAX_CONCURRENT_JOBS
        self.poll_seconds = poll_seconds
        self.id = f"{socket.gethostname()}-{os.getpid()}-{uuid4().hex[:6]}"
        self.stopping = threading.Event()

    def run(self) -> None:
        """Run jobs until `stopping` is set. Unfinished jobs go back to the queue."""
        logger.info("Worker %s started", self.id)
        running: set[Future[None]] = set()
        next_beat = next_cleanup = 0.0
        with ThreadPoolExecutor(self.slots) as pool:
            while not self.stopping.is_set():
                claim = None
                try:
                    if time.monotonic() >= next_beat:
                        self.repo.heartbeat(self.id)
                        next_beat = time.monotonic() + settings.WORKER_HEARTBEAT_SECONDS
                    if time.monotonic() >= next_cleanup:
                        next_cleanup = time.monotonic() + settings.CLEANUP_INTERVAL_SECONDS
                        self.clean_up()
                    running = {job for job in running if not job.done()}
                    if len(running) < self.slots:
                        claim = self.repo.claim(self.id)
                except Exception as err:  # The database may be busy. Try again
                    logger.error("Worker loop failed with %s", type(err).__name__)
                if claim:
                    running.add(pool.submit(self.process, claim))
                else:
                    self.stopping.wait(self.poll_seconds)
        try:
            self.repo.forget_worker(self.id)
        except Exception as err:
            logger.error("Worker could not sign off: %s", type(err).__name__)
        logger.info("Worker %s stopped", self.id)

    def clean_up(self) -> None:
        self.storage.purge_expired()
        self.repo.purge()

    def process(self, claim: Claim) -> None:
        """Run one job in a process of its own and store the outcome."""
        output = self.storage.create_intermediate_path(prefix=f"job_{claim.job_id}", suffix=".out")
        started = time.monotonic()
        checked = 0.0
        lost = False

        def cancelled() -> bool:
            nonlocal checked, lost
            if time.monotonic() - checked > 0.5:
                checked = time.monotonic()
                lost = not self.repo.still_claimed(claim)
            return lost or self.stopping.is_set()

        try:
            metadata = self._run(claim, output, cancelled)
            outcome = self._store(claim, output, metadata)
        except Cancelled:
            if not lost:
                self.repo.release(claim)
            outcome = "stopped"
        except ToolError as err:
            self.repo.finish(claim, error=JobErrorDetail(
                code=err.code, message=err.message, details=err.details,
                retryable=err.retryable, correlationId=claim.correlation_id,
            ))
            outcome = err.code
        except Exception as err:  # The job must reach a final state
            logger.error("Job %s failed with %s", claim.job_id, type(err).__name__)
            self.repo.finish(claim, error=JobErrorDetail(
                code="PROCESSING_FAILED", message="The file could not be processed.",
                details={"errorType": type(err).__name__}, correlationId=claim.correlation_id,
            ))
            outcome = "PROCESSING_FAILED"
        finally:
            for path in output.parent.glob(f"{output.stem}*"):
                self.storage.cleanup_intermediate(path)
        logger.info("Job %s (%s) ended after %.1f s: %s", claim.job_id, claim.tool_id,
                    time.monotonic() - started, outcome)

    def _run(self, claim: Claim, output: Path, cancelled: Callable[[], bool]) -> dict[str, object]:
        if claim.parameters is None:
            raise ToolError("The settings of this job are no longer available. Start it again.",
                            "JOB_INTERRUPTED", retryable=True)
        inputs = [self.storage.get_file_path(UUID(f["fileId"])) for f in claim.files]
        found = [path for path in inputs if path]
        if len(found) != len(inputs):
            raise ToolError("An uploaded file has expired. Upload it again.", "FILE_EXPIRED")
        result: dict[str, object] = run_isolated(
            run_tool, claim.tool_id, found, output, claim.parameters, cancelled=cancelled
        )
        return result

    def _store(self, claim: Claim, output: Path, metadata: dict[str, object]) -> str:
        extension = str(metadata["outputFormat"]).lower().lstrip(".")
        file_id = uuid4()
        meta = self.storage.save_output(
            file_id, f"{Path(claim.files[0]['filename']).stem}_processed.{extension}", output,
            OUTPUT_TYPES[extension],
        )
        self.repo.record_file_owner(
            file_id, claim.owner_id, "output", size_bytes=meta.size_bytes,
            quota_key=self.repo.get_quota_key(UUID(claim.files[0]["fileId"])),
            expires_at=meta.expires_at,
        )
        kept = self.repo.finish(claim, result=JobResult(
            outputFileId=file_id, filename=meta.filename, sizeBytes=meta.size_bytes,
            downloadUrl=f"{settings.API_V1_STR}/jobs/{claim.job_id}/download",
            mimeType=meta.content_type, expiresAt=meta.expires_at,
            metadata=json.loads(json.dumps(metadata, default=str)),
        ))
        if not kept:  # Cancelled at the last moment
            self.storage.delete_file(file_id)
            return "cancelled"
        return "succeeded"


def main() -> None:
    worker = Worker()
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda *_: worker.stopping.set())
    worker.run()


if __name__ == "__main__":
    main()
