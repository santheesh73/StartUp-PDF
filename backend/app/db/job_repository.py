"""Jobs, their encrypted parameters, and the owners of files."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from app.core import secrets
from app.core.config import settings
from app.db.database import DatabaseManager, get_db_manager
from app.schemas.job import JobErrorDetail, JobRequest, JobResponse, JobResult, JobStatus

ACTIVE = "('queued', 'processing')"


class IdempotencyConflict(Exception):
    """The key was already used for a different request."""


@dataclass(frozen=True)
class Claim:
    """A job that one worker may run. A later attempt by another worker makes it void."""

    job_id: UUID
    tool_id: str
    files: list[dict[str, Any]]
    parameters: dict[str, Any] | None  # None if they cannot be decrypted
    owner_id: str | None
    correlation_id: str | None
    worker_id: str
    attempt: int


def _iso(when: datetime | None = None) -> str:
    return (when or datetime.now(UTC)).isoformat(timespec="microseconds")


def _ago(seconds: float) -> str:
    return _iso(datetime.now(UTC) - timedelta(seconds=seconds))


class JobRepository:
    def __init__(self, db: DatabaseManager | None = None) -> None:
        self.db = db or get_db_manager()

    # Files

    def record_file_owner(
        self, file_id: UUID, owner_id: str | None, category: str, *, size_bytes: int = 0,
        quota_key: str | None = None, expires_at: datetime | None = None,
    ) -> None:
        expires = expires_at or datetime.now(UTC) + timedelta(
            minutes=settings.FILE_RETENTION_MINUTES
        )
        with self.db.connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO file_ownership (file_id, owner_id, category, created_at, "
                "size_bytes, quota_key, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(file_id), owner_id, category, _iso(), size_bytes, quota_key, _iso(expires)),
            )

    def get_file_owner(self, file_id: UUID) -> str | None:
        row = self._file(file_id)
        return row["owner_id"] if row else None

    def get_quota_key(self, file_id: UUID) -> str | None:
        row = self._file(file_id)
        return row["quota_key"] if row else None

    def _file(self, file_id: UUID) -> Any:
        with self.db.connection() as conn:
            return conn.execute(
                "SELECT * FROM file_ownership WHERE file_id = ?", (str(file_id),)
            ).fetchone()

    def storage_used(self, quota_key: str) -> int:
        with self.db.connection() as conn:
            return int(conn.execute(
                "SELECT COALESCE(SUM(size_bytes), 0) FROM file_ownership "
                "WHERE quota_key = ? AND expires_at > ?", (quota_key, _iso()),
            ).fetchone()[0])

    # Jobs, as the API uses them

    def create_job(
        self, job: JobResponse, request: JobRequest, owner_id: str | None,
        idempotency_key: str | None,
    ) -> JobResponse:
        """Store the job. Returns the earlier one if this request was already sent."""
        files = sorted(str(f.fileId) for f in request.files)
        # People without an account are told apart by their files, whose ids are secret
        scope = f"user:{owner_id}" if owner_id else f"files:{secrets.fingerprint(files)}"
        request_hash = secrets.fingerprint(
            [request.toolId, request.parameters, [str(f.fileId) for f in request.files]]
        )
        now = _iso()
        expires = _iso(datetime.now(UTC) + timedelta(minutes=settings.JOB_RETENTION_MINUTES))
        with self.db.transaction() as conn:
            if idempotency_key:
                conn.execute(
                    "UPDATE jobs SET idempotency_key = NULL WHERE idempotency_scope = ? "
                    "AND idempotency_key = ? AND (expires_at <= ? OR status = 'expired' "
                    "OR json_extract(result_json, '$.expiresAt') <= ?)",
                    (scope, idempotency_key, now, now),
                )
                earlier = conn.execute(
                    "SELECT * FROM jobs WHERE idempotency_scope = ? AND idempotency_key = ?",
                    (scope, idempotency_key),
                ).fetchone()
                if earlier:
                    if earlier["request_hash"] != request_hash:
                        raise IdempotencyConflict
                    return _job(earlier)
            conn.execute(
                "INSERT INTO jobs (job_id, owner_id, tool_id, status, progress_percent, "
                "files_json, parameters_json, idempotency_key, idempotency_scope, request_hash, "
                "correlation_id, created_at, expires_at) "
                "VALUES (?, ?, ?, 'queued', 0, ?, '{}', ?, ?, ?, ?, ?, ?)",
                (str(job.jobId), owner_id, job.toolId,
                 json.dumps([f.model_dump(mode="json") for f in request.files]),
                 idempotency_key, scope, request_hash, request.correlationId,
                 _iso(job.createdAt), expires),
            )
            conn.execute(
                "INSERT INTO job_secrets VALUES (?, ?)",
                (str(job.jobId), secrets.encrypt(str(job.jobId), request.parameters)),
            )
        return job

    def get_job(self, job_id: UUID) -> tuple[JobResponse, str | None] | None:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (str(job_id),)).fetchone()
        return (_job(row), row["owner_id"]) if row else None

    def cancel(self, job_id: UUID) -> bool:
        """Cancel a job that has not ended. The worker sees this and stops its process."""
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (str(job_id),)).fetchone()
            changed = conn.execute(
                "UPDATE jobs SET status = 'cancelled', cancelled = 1, completed_at = ? "
                f"WHERE job_id = ? AND status IN {ACTIVE}", (_iso(), str(job_id)),
            ).rowcount
            conn.execute(
                "DELETE FROM job_secrets WHERE job_id = ? AND NOT EXISTS (SELECT 1 FROM jobs "
                f"WHERE job_id = ? AND status IN {ACTIVE})", (str(job_id), str(job_id)),
            )
            if changed:
                _count(conn, row["tool_id"], "cancelled", row["started_at"])
        return bool(changed)

    def expire(self, job_id: UUID) -> None:
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE jobs SET status = 'expired' WHERE job_id = ? AND status = 'succeeded'",
                (str(job_id),),
            )

    # Jobs, as the worker uses them

    def claim(self, worker_id: str) -> Claim | None:
        """Take one waiting job, or one whose worker has stopped."""
        lost = _ago(settings.WORKER_LOST_SECONDS)
        now = _iso()
        with self.db.transaction() as conn:
            for row in conn.execute(
                "SELECT * FROM jobs WHERE status = 'processing' "
                "AND COALESCE(heartbeat_at, started_at) < ? AND retry_count >= ?",
                (lost, settings.JOB_MAX_RETRIES),
            ).fetchall():
                error = JobErrorDetail(
                    code="WORKER_LOST", message="Processing was interrupted several times.",
                    retryable=True, correlationId=row["correlation_id"],
                )
                conn.execute(
                    "UPDATE jobs SET status = 'failed', error_json = ?, completed_at = ? "
                    "WHERE job_id = ?", (error.model_dump_json(), now, row["job_id"]),
                )
                conn.execute("DELETE FROM job_secrets WHERE job_id = ?", (row["job_id"],))
                _count(conn, row["tool_id"], "WORKER_LOST", row["started_at"])
            row = conn.execute(
                "SELECT * FROM jobs WHERE status = 'queued' OR (status = 'processing' "
                "AND COALESCE(heartbeat_at, started_at) < ?) ORDER BY created_at LIMIT 1",
                (lost,),
            ).fetchone()
            if not row:
                return None
            attempt = row["retry_count"] + (row["status"] == "processing")
            conn.execute(
                "UPDATE jobs SET status = 'processing', progress_percent = 10, worker_id = ?, "
                "started_at = ?, heartbeat_at = ?, retry_count = ? WHERE job_id = ?",
                (worker_id, now, now, attempt, row["job_id"]),
            )
            secret = conn.execute(
                "SELECT data FROM job_secrets WHERE job_id = ?", (row["job_id"],)
            ).fetchone()
        try:
            parameters = secrets.decrypt(row["job_id"], secret["data"]) if secret else None
        except secrets.SecretsUnavailable:
            parameters = None
        return Claim(
            UUID(row["job_id"]), row["tool_id"], json.loads(row["files_json"]), parameters,
            row["owner_id"], row["correlation_id"], worker_id, attempt,
        )

    def still_claimed(self, claim: Claim) -> bool:
        with self.db.connection() as conn:
            return conn.execute(
                "SELECT 1 FROM jobs WHERE job_id = ? AND status = 'processing' "
                "AND worker_id = ? AND retry_count = ?",
                (str(claim.job_id), claim.worker_id, claim.attempt),
            ).fetchone() is not None

    def finish(
        self, claim: Claim, result: JobResult | None = None, error: JobErrorDetail | None = None
    ) -> bool:
        """Store the outcome. False if the job was cancelled or given to another worker."""
        with self.db.transaction() as conn:
            changed = conn.execute(
                "UPDATE jobs SET status = ?, progress_percent = ?, result_json = ?, "
                "error_json = ?, completed_at = ? WHERE job_id = ? AND status = 'processing' "
                "AND worker_id = ? AND retry_count = ?",
                ("succeeded" if result else "failed", 100 if result else 10,
                 result.model_dump_json() if result else None,
                 error.model_dump_json() if error else None,
                 _iso(), str(claim.job_id), claim.worker_id, claim.attempt),
            ).rowcount
            if changed:
                conn.execute("DELETE FROM job_secrets WHERE job_id = ?", (str(claim.job_id),))
                started = conn.execute(
                    "SELECT started_at FROM jobs WHERE job_id = ?", (str(claim.job_id),)
                ).fetchone()[0]
                _count(conn, claim.tool_id, error.code if error else "succeeded", started)
        return bool(changed)

    def release(self, claim: Claim) -> None:
        """Give the job back because this worker is shutting down."""
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE jobs SET status = 'queued', progress_percent = 0, worker_id = NULL "
                "WHERE job_id = ? AND status = 'processing' AND worker_id = ? "
                "AND retry_count = ?", (str(claim.job_id), claim.worker_id, claim.attempt),
            )

    def heartbeat(self, worker_id: str) -> None:
        with self.db.transaction() as conn:
            conn.execute("INSERT OR REPLACE INTO workers VALUES (?, ?)", (worker_id, _iso()))
            conn.execute(
                "UPDATE jobs SET heartbeat_at = ? WHERE worker_id = ? AND status = 'processing'",
                (_iso(), worker_id),
            )

    def forget_worker(self, worker_id: str) -> None:
        with self.db.connection() as conn:
            conn.execute("DELETE FROM workers WHERE worker_id = ?", (worker_id,))

    # Operation

    def workers_running(self) -> int:
        with self.db.connection() as conn:
            return int(conn.execute(
                "SELECT COUNT(*) FROM workers WHERE last_seen > ?",
                (_ago(settings.WORKER_LOST_SECONDS),),
            ).fetchone()[0])

    def totals(self) -> dict[str, Any]:
        """Numbers for monitoring. None of them leads to a person or a file."""
        with self.db.connection() as conn:
            waiting, oldest = conn.execute(
                "SELECT COUNT(*), MIN(created_at) FROM jobs WHERE status = 'queued'"
            ).fetchone()
            return {
                "ended": [tuple(row) for row in conn.execute(
                    "SELECT tool_id, outcome, count, seconds FROM job_stats ORDER BY 1, 2"
                )],
                "queued": waiting,
                "oldest_seconds": _seconds_since(oldest) if oldest else 0.0,
                "processing": conn.execute(
                    "SELECT COUNT(*) FROM jobs WHERE status = 'processing'"
                ).fetchone()[0],
                "stored_bytes": conn.execute(
                    "SELECT COALESCE(SUM(size_bytes), 0) FROM file_ownership WHERE expires_at > ?",
                    (_iso(),),
                ).fetchone()[0],
                "heartbeat": conn.execute("SELECT MAX(last_seen) FROM workers").fetchone()[0],
            }

    def purge(self) -> int:
        """Delete every row that has expired."""
        now = _iso()
        minute = int(datetime.now(UTC).timestamp()) // 60
        old_file = _ago(settings.FILE_RETENTION_MINUTES * 60)
        with self.db.transaction() as conn:
            return sum(conn.execute(sql, values).rowcount for sql, values in (
                ("DELETE FROM jobs WHERE expires_at <= ?", (now,)),  # Also deletes the secrets
                ("DELETE FROM job_secrets WHERE job_id IN (SELECT job_id FROM jobs "
                 f"WHERE status NOT IN {ACTIVE})", ()),
                ("DELETE FROM sessions WHERE expires_at <= ?", (now,)),
                ("DELETE FROM file_ownership WHERE expires_at <= ? "
                 "OR (expires_at IS NULL AND created_at <= ?)", (now, old_file)),
                ("DELETE FROM rate_limits WHERE window_start < ?", (minute - 1,)),
                ("DELETE FROM workers WHERE last_seen <= ?", (_ago(3600),)),
            ))


def _seconds_since(when: str) -> float:
    return max(0.0, (datetime.now(UTC) - datetime.fromisoformat(when)).total_seconds())


def _count(conn: sqlite3.Connection, tool_id: str, outcome: str, started: str | None) -> None:
    conn.execute(
        "INSERT INTO job_stats VALUES (?, ?, 1, ?) ON CONFLICT DO UPDATE SET "
        "count = count + 1, seconds = seconds + excluded.seconds",
        (tool_id, outcome, _seconds_since(started) if started else 0.0),
    )


def _job(row: sqlite3.Row) -> JobResponse:
    return JobResponse(
        jobId=UUID(row["job_id"]),
        toolId=row["tool_id"],
        status=JobStatus(row["status"]),
        progressPercent=row["progress_percent"],
        createdAt=datetime.fromisoformat(row["created_at"]),
        completedAt=datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None,
        result=JobResult.model_validate_json(row["result_json"]) if row["result_json"] else None,
        error=JobErrorDetail.model_validate_json(row["error_json"]) if row["error_json"] else None,
    )
