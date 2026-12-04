"""Persistent Job & File Ownership Repository backed by SQLite WAL."""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.core.config import settings
from app.db.database import DatabaseManager, get_db_manager
from app.schemas.job import (
    JobErrorDetail,
    JobRequest,
    JobResponse,
    JobResult,
    JobStatus,
)


class JobRepository:
    """Concurrency-safe persistent repository for jobs and file ownership."""

    def __init__(self, db: DatabaseManager | None = None) -> None:
        self.db = db or get_db_manager()

    def record_file_owner(self, file_id: UUID, owner_id: str | None, category: str) -> None:
        now = datetime.now(UTC).isoformat()
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO file_ownership (file_id, owner_id, category, created_at)
                VALUES (?, ?, ?, ?);
                """,
                (str(file_id), owner_id, category, now),
            )

    def get_file_owner(self, file_id: UUID) -> str | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT owner_id FROM file_ownership WHERE file_id = ?;",
                (str(file_id),),
            ).fetchone()
            return str(row["owner_id"]) if row and row["owner_id"] is not None else None

    def save_job(
        self,
        job: JobResponse,
        request: JobRequest,
        owner_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> None:
        files_json = json.dumps([f.model_dump(mode="json") for f in request.files])
        params_json = json.dumps(request.parameters)
        result_json = json.dumps(job.result.model_dump(mode="json")) if job.result else None
        error_json = json.dumps(job.error.model_dump(mode="json")) if job.error else None
        expires_at = (
            datetime.now(UTC) + timedelta(minutes=settings.JOB_RETENTION_MINUTES)
        ).isoformat()

        with self.db.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO jobs (
                        job_id, owner_id, tool_id, status, progress_percent,
                        files_json, parameters_json, result_json, error_json,
                        idempotency_key, correlation_id, worker_id, retry_count,
                        created_at, started_at, completed_at, expires_at, cancelled
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        str(job.jobId),
                        owner_id,
                        job.toolId,
                        job.status.value,
                        job.progressPercent,
                        files_json,
                        params_json,
                        result_json,
                        error_json,
                        idempotency_key,
                        request.correlationId,
                        None,
                        0,
                        job.createdAt.isoformat(),
                        None,
                        job.completedAt.isoformat() if job.completedAt else None,
                        expires_at,
                        1 if job.status == JobStatus.CANCELLED else 0,
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise

    def update_job(
        self,
        job: JobResponse,
        worker_id: str | None = None,
        started_at: datetime | None = None,
    ) -> None:
        result_json = json.dumps(job.result.model_dump(mode="json")) if job.result else None
        error_json = json.dumps(job.error.model_dump(mode="json")) if job.error else None
        with self.db.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                conn.execute(
                    """
                    UPDATE jobs SET
                        status = ?,
                        progress_percent = ?,
                        result_json = ?,
                        error_json = ?,
                        worker_id = COALESCE(?, worker_id),
                        started_at = COALESCE(?, started_at),
                        completed_at = ?,
                        cancelled = ?
                    WHERE job_id = ?;
                    """,
                    (
                        job.status.value,
                        job.progressPercent,
                        result_json,
                        error_json,
                        worker_id,
                        started_at.isoformat() if started_at else None,
                        job.completedAt.isoformat() if job.completedAt else None,
                        1 if job.status == JobStatus.CANCELLED else 0,
                        str(job.jobId),
                    ),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise

    def get_job(self, job_id: UUID) -> tuple[JobResponse, JobRequest, str | None] | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?;",
                (str(job_id),),
            ).fetchone()
            if not row:
                return None
            return self._row_to_models(row)

    def get_job_by_idempotency_key(
        self, key: str, owner_id: str | None = None
    ) -> JobResponse | None:
        now = datetime.now(UTC)
        now_iso = now.isoformat()
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT * FROM jobs
                WHERE idempotency_key = ?
                  AND status != 'expired'
                  AND expires_at > ?
                  AND (owner_id = ? OR (? IS NULL AND owner_id IS NULL))
                ORDER BY created_at DESC
                LIMIT 1;
                """,
                (key, now_iso, owner_id, owner_id),
            ).fetchone()
            if not row:
                return None
            job, _, _ = self._row_to_models(row)
            if job.result and job.result.expiresAt and now > job.result.expiresAt:
                job.status = JobStatus.EXPIRED
                self.update_job(job)
                return None
            return job

    def claim_next_queued_job(
        self, worker_id: str, stale_seconds: int = 120
    ) -> tuple[JobResponse, JobRequest] | None:
        """Atomically claim one queued job (or stale crashed processing job) for a worker."""
        now = datetime.now(UTC)
        stale_cutoff = (now - timedelta(seconds=stale_seconds)).isoformat()
        with self.db.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                row = conn.execute(
                    """
                    SELECT * FROM jobs
                    WHERE (status = 'queued' AND error_json IS NULL AND cancelled = 0)
                       OR (status = 'processing' AND started_at IS NOT NULL
                           AND started_at < ? AND cancelled = 0 AND retry_count < 2)
                    ORDER BY created_at ASC
                    LIMIT 1;
                    """,
                    (stale_cutoff,),
                ).fetchone()
                if not row:
                    conn.execute("COMMIT;")
                    return None

                is_retry = row["status"] == "processing"
                new_retry = int(row["retry_count"]) + (1 if is_retry else 0)
                started_iso = now.isoformat()
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'processing',
                        progress_percent = 10,
                        worker_id = ?,
                        started_at = ?,
                        retry_count = ?
                    WHERE job_id = ?;
                    """,
                    (worker_id, started_iso, new_retry, row["job_id"]),
                )
                updated_row = conn.execute(
                    "SELECT * FROM jobs WHERE job_id = ?;",
                    (row["job_id"],),
                ).fetchone()
                conn.execute("COMMIT;")
                if not updated_row:
                    return None
                job, req, _ = self._row_to_models(updated_row)
                return job, req
            except Exception:
                conn.execute("ROLLBACK;")
                raise

    def purge_expired_jobs(self) -> int:
        now_iso = datetime.now(UTC).isoformat()
        with self.db.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                cur = conn.execute(
                    "DELETE FROM jobs WHERE expires_at < ?;",
                    (now_iso,),
                )
                deleted = cur.rowcount
                conn.execute("COMMIT;")
                return deleted
            except Exception:
                conn.execute("ROLLBACK;")
                raise

    @staticmethod
    def _row_to_models(r: sqlite3.Row) -> tuple[JobResponse, JobRequest, str | None]:
        result = (
            JobResult.model_validate(json.loads(r["result_json"]))
            if r["result_json"]
            else None
        )
        error = (
            JobErrorDetail.model_validate(json.loads(r["error_json"]))
            if r["error_json"]
            else None
        )
        job = JobResponse(
            jobId=UUID(r["job_id"]),
            toolId=r["tool_id"],
            status=JobStatus(r["status"]),
            progressPercent=int(r["progress_percent"]),
            createdAt=datetime.fromisoformat(r["created_at"]),
            completedAt=datetime.fromisoformat(r["completed_at"]) if r["completed_at"] else None,
            result=result,
            error=error,
        )
        req = JobRequest(
            toolId=r["tool_id"],
            files=json.loads(r["files_json"]),
            parameters=json.loads(r["parameters_json"]),
            idempotencyKey=r["idempotency_key"],
            correlationId=r["correlation_id"],
        )
        owner_id = str(r["owner_id"]) if r["owner_id"] is not None else None
        return job, req, owner_id
