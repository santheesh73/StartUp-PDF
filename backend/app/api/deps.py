from functools import lru_cache

from fastapi import Depends, Header, HTTPException, status

from app.core.config import settings
from app.core.rate_limiter import RateLimiter
from app.db.database import DatabaseManager, get_db_manager
from app.db.job_repository import JobRepository
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.interfaces.engine import BackendPdfEngine
from app.services.auth_service import AuthService
from app.services.job_service import JobService
from app.storage.interface import FileStorage
from app.storage.local_storage import LocalStorage


@lru_cache
def get_storage() -> FileStorage:
    """Return shared application file storage adapter instance."""
    return LocalStorage()


@lru_cache
def get_engine() -> BackendPdfEngine:
    """Return shared PDF processing engine adapter instance."""
    return StandardPdfEngine()


@lru_cache
def get_db() -> DatabaseManager:
    """Return shared SQLite database manager."""
    return get_db_manager()


@lru_cache
def get_job_repository() -> JobRepository:
    """Return shared persistent job and ownership repository."""
    return JobRepository(db=get_db())


@lru_cache
def get_auth_service() -> AuthService:
    """Return shared authentication service."""
    return AuthService(db=get_db())


@lru_cache
def get_rate_limiter() -> RateLimiter:
    """Return shared multi-worker rate limiter."""
    return RateLimiter(db=get_db())


@lru_cache
def get_job_service() -> JobService:
    """Return shared processing job orchestration service."""
    return JobService(
        storage=get_storage(),
        engine=get_engine(),
        repository=get_job_repository(),
    )


def get_optional_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
    auth_service: AuthService = Depends(get_auth_service),
) -> dict[str, object] | None:
    """Validate Bearer token if supplied; enforce auth when AUTH_REQUIRED is True."""
    if not authorization:
        if settings.AUTH_REQUIRED:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "UNAUTHORIZED", "message": "Authentication required."},
                headers={"WWW-Authenticate": "Bearer"},
            )
        return None

    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHORIZED", "message": "Invalid Authorization header format."},
            headers={"WWW-Authenticate": "Bearer"},
        )
    return auth_service.verify_token(parts[1].strip(), expected_type="access")


def get_required_user(
    user: dict[str, object] | None = Depends(get_optional_user),
) -> dict[str, object]:
    """Require an authenticated user regardless of AUTH_REQUIRED setting."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHORIZED", "message": "Bearer authentication required."},
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def enforce_resource_ownership(
    owner_id: str | None,
    current_user: dict[str, object] | None,
) -> None:
    """Enforce multi-tenant isolation whenever a resource has an owner."""
    if owner_id is None:
        return
    caller_id = str(current_user["sub"]) if current_user and "sub" in current_user else None
    if caller_id != owner_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "You do not have permission to access this resource.",
            },
        )
