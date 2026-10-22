from functools import lru_cache

from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.interfaces.engine import BackendPdfEngine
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
def get_job_service() -> JobService:
    """Return shared processing job orchestration service."""
    return JobService(storage=get_storage(), engine=get_engine())
