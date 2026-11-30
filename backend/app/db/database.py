"""SQLite WAL-mode persistence and reversible schema migrations."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import settings
from app.core.logging import logger


class DatabaseManager:
    """Thread-safe and multi-worker-safe SQLite database manager."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or settings.DB_PATH).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate_up()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=10.0,
            isolation_level=None,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
        finally:
            conn.close()

    def migrate_up(self) -> None:
        """Apply pending forward migrations idempotently."""
        with self.connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
                """
            )
            row = conn.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
            current = int(row["v"]) if row and row["v"] is not None else 0

            if current < 1:
                conn.execute("BEGIN IMMEDIATE;")
                try:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS users (
                            user_id TEXT PRIMARY KEY,
                            email TEXT UNIQUE NOT NULL,
                            password_hash TEXT NOT NULL,
                            created_at TEXT NOT NULL
                        );
                        """
                    )
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS sessions (
                            jti TEXT PRIMARY KEY,
                            user_id TEXT NOT NULL,
                            refresh_token_hash TEXT NOT NULL,
                            expires_at TEXT NOT NULL,
                            revoked INTEGER NOT NULL DEFAULT 0,
                            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                        );
                        """
                    )
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS file_ownership (
                            file_id TEXT PRIMARY KEY,
                            owner_id TEXT,
                            category TEXT NOT NULL,
                            created_at TEXT NOT NULL
                        );
                        """
                    )
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS jobs (
                            job_id TEXT PRIMARY KEY,
                            owner_id TEXT,
                            tool_id TEXT NOT NULL,
                            status TEXT NOT NULL,
                            progress_percent INTEGER NOT NULL DEFAULT 0,
                            files_json TEXT NOT NULL,
                            parameters_json TEXT NOT NULL,
                            result_json TEXT,
                            error_json TEXT,
                            idempotency_key TEXT,
                            correlation_id TEXT,
                            worker_id TEXT,
                            retry_count INTEGER NOT NULL DEFAULT 0,
                            created_at TEXT NOT NULL,
                            started_at TEXT,
                            completed_at TEXT,
                            expires_at TEXT NOT NULL,
                            cancelled INTEGER NOT NULL DEFAULT 0
                        );
                        """
                    )
                    conn.execute(
                        "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, created_at);"
                    )
                    conn.execute(
                        "CREATE INDEX IF NOT EXISTS idx_jobs_idem ON jobs(idempotency_key);"
                    )
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS rate_limits (
                            bucket_key TEXT PRIMARY KEY,
                            count INTEGER NOT NULL,
                            window_start INTEGER NOT NULL
                        );
                        """
                    )
                    conn.execute(
                        "INSERT INTO schema_migrations(version, applied_at) VALUES (1, ?);",
                        (datetime.now(UTC).isoformat(),),
                    )
                    conn.execute("COMMIT;")
                    logger.info("Applied database migration v1 at %s", self.db_path)
                except Exception:
                    conn.execute("ROLLBACK;")
                    raise

    def migrate_down_v1(self) -> None:
        """Reversible downgrade for testing fresh schema rollback."""
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                for tbl in ("rate_limits", "jobs", "file_ownership", "sessions", "users"):
                    conn.execute(f"DROP TABLE IF EXISTS {tbl};")
                conn.execute("DELETE FROM schema_migrations WHERE version = 1;")
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise


_default_db: DatabaseManager | None = None


def get_db_manager() -> DatabaseManager:
    """Return singleton database manager instance."""
    global _default_db
    if _default_db is None:
        _default_db = DatabaseManager()
    return _default_db
