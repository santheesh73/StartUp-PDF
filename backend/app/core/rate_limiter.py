"""Multi-worker shared API rate limiter backed by SQLite WAL."""

import time

from fastapi import HTTPException, Request, status

from app.core.config import settings
from app.core.http import client_address
from app.db.database import DatabaseManager, get_db_manager


class RateLimiter:
    """Fixed-window atomic rate limiter shared across backend worker processes."""

    def __init__(self, db: DatabaseManager | None = None) -> None:
        self.db = db or get_db_manager()

    def check(self, bucket_key: str, limit: int, window_seconds: int = 60) -> None:
        if not settings.RATE_LIMIT_ENABLED or limit <= 0:
            return
        now_sec = int(time.time())
        current_window = now_sec // window_seconds

        with self.db.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                row = conn.execute(
                    "SELECT count, window_start FROM rate_limits WHERE bucket_key = ?;",
                    (bucket_key,),
                ).fetchone()
                if row and int(row["window_start"]) == current_window:
                    new_count = int(row["count"]) + 1
                    if new_count > limit:
                        conn.execute("COMMIT;")
                        retry_after = max(1, window_seconds - (now_sec % window_seconds))
                        raise HTTPException(
                            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail={
                                "code": "RATE_LIMIT_EXCEEDED",
                                "message": (
                                    f"Rate limit exceeded ({limit} requests/{window_seconds}s). "
                                    f"Retry in {retry_after}s."
                                ),
                                "details": {"retryAfterSeconds": retry_after, "limit": limit},
                            },
                            headers={"Retry-After": str(retry_after)},
                        )
                    conn.execute(
                        "UPDATE rate_limits SET count = ? WHERE bucket_key = ?;",
                        (new_count, bucket_key),
                    )
                else:
                    conn.execute(
                        "INSERT OR REPLACE INTO rate_limits (bucket_key, count, window_start) "
                        "VALUES (?, 1, ?);",
                        (bucket_key, current_window),
                    )
                conn.execute("COMMIT;")
            except HTTPException:
                raise
            except Exception:
                conn.execute("ROLLBACK;")
                raise


def client_rate_key(request: Request, scope: str, user_id: str | None = None) -> str:
    """Build deterministic rate-limit bucket key for authenticated or anonymous callers."""
    identity = user_id or client_address(request)
    return f"{scope}:{identity}"
