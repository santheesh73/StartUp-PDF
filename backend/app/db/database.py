"""SQLite database in WAL mode, and its migrations."""

import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import settings
from app.core.logging import logger


def _first(conn: sqlite3.Connection) -> None:
    for statement in (
        """CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, created_at TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS sessions (
            jti TEXT PRIMARY KEY, user_id TEXT NOT NULL, refresh_token_hash TEXT NOT NULL,
            expires_at TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE)""",
        """CREATE TABLE IF NOT EXISTS file_ownership (
            file_id TEXT PRIMARY KEY, owner_id TEXT, category TEXT NOT NULL,
            created_at TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY, owner_id TEXT, tool_id TEXT NOT NULL,
            status TEXT NOT NULL, progress_percent INTEGER NOT NULL DEFAULT 0,
            files_json TEXT NOT NULL, parameters_json TEXT NOT NULL,
            result_json TEXT, error_json TEXT, idempotency_key TEXT, correlation_id TEXT,
            worker_id TEXT, retry_count INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
            started_at TEXT, completed_at TEXT, expires_at TEXT NOT NULL,
            cancelled INTEGER NOT NULL DEFAULT 0)""",
        "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_jobs_idem ON jobs(idempotency_key)",
        """CREATE TABLE IF NOT EXISTS rate_limits (
            bucket_key TEXT PRIMARY KEY, count INTEGER NOT NULL,
            window_start INTEGER NOT NULL)""",
    ):
        conn.execute(statement)


def _second(conn: sqlite3.Connection) -> None:
    """Separate encrypted secrets, unique idempotency keys, heartbeats and storage use."""
    for statement in (
        "ALTER TABLE jobs ADD COLUMN heartbeat_at TEXT",
        "ALTER TABLE jobs ADD COLUMN request_hash TEXT",
        "ALTER TABLE jobs ADD COLUMN idempotency_scope TEXT",
        "ALTER TABLE file_ownership ADD COLUMN size_bytes INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE file_ownership ADD COLUMN quota_key TEXT",
        "ALTER TABLE file_ownership ADD COLUMN expires_at TEXT",
        "CREATE INDEX idx_files_quota ON file_ownership(quota_key)",
        """CREATE TABLE job_secrets (
            job_id TEXT PRIMARY KEY REFERENCES jobs(job_id) ON DELETE CASCADE,
            data BLOB NOT NULL)""",
        "CREATE TABLE workers (worker_id TEXT PRIMARY KEY, last_seen TEXT NOT NULL)",
        # Old jobs hold passwords and keys as plain text. Unfinished ones cannot continue.
        "UPDATE jobs SET idempotency_key = NULL",
        "DROP INDEX IF EXISTS idx_jobs_idem",
        """CREATE UNIQUE INDEX idx_jobs_idempotency ON jobs(idempotency_scope, idempotency_key)
            WHERE idempotency_key IS NOT NULL""",
    ):
        conn.execute(statement)
    error = json.dumps({
        "code": "JOB_INTERRUPTED", "message": "The server was updated. Start the job again.",
        "details": {}, "retryable": True, "correlationId": None,
    })
    conn.execute(
        "UPDATE jobs SET status = 'failed', error_json = ?, completed_at = ? "
        "WHERE status IN ('queued', 'pending', 'processing')",
        (error, datetime.now(UTC).isoformat()),
    )
    conn.execute("UPDATE jobs SET parameters_json = '{}'")


def _third(conn: sqlite3.Connection) -> None:
    """Totals that outlive the jobs. They name the tool and the outcome, never a person or file."""
    conn.execute(
        """CREATE TABLE job_stats (
            tool_id TEXT NOT NULL, outcome TEXT NOT NULL, count INTEGER NOT NULL,
            seconds REAL NOT NULL, PRIMARY KEY (tool_id, outcome))"""
    )


MIGRATIONS: list[Callable[[sqlite3.Connection], None]] = [_first, _second, _third]


class DatabaseManager:
    """Opens connections. Each caller uses its own, so threads and programs can share the file."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or settings.DB_PATH).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate_up()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(
            str(self.db_path), timeout=10.0, isolation_level=None, check_same_thread=False
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA secure_delete=ON")  # Overwrite deleted rows
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """A write transaction that is rolled back on any error."""
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")

    def migrate_up(self) -> None:
        with self.connection() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
        for version, migrate in enumerate(MIGRATIONS, 1):
            with self.transaction() as conn:  # The API and the worker may start together
                done = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
                if (done or 0) >= version:
                    continue
                had_jobs = version == 2 and conn.execute("SELECT 1 FROM jobs LIMIT 1").fetchone()
                migrate(conn)
                conn.execute(
                    "INSERT INTO schema_migrations VALUES (?, ?)",
                    (version, datetime.now(UTC).isoformat()),
                )
            logger.info("Applied database migration v%d", version)
            if had_jobs:  # Remove the plain text secrets from the free space of the file too
                with self.connection() as conn:
                    conn.execute("VACUUM")
                    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def migrate_down_v1(self) -> None:
        """Remove every table. For tests of a fresh start."""
        with self.transaction() as conn:
            for table in ("job_stats", "workers", "job_secrets", "rate_limits", "jobs",
                          "file_ownership", "sessions", "users", "schema_migrations"):
                conn.execute(f"DROP TABLE IF EXISTS {table}")


_default_db: DatabaseManager | None = None


def get_db_manager() -> DatabaseManager:
    """Return singleton database manager instance."""
    global _default_db
    if _default_db is None:
        _default_db = DatabaseManager()
    return _default_db
