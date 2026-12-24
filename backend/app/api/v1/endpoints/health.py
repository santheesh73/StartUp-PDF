import shutil
import sqlite3
from datetime import datetime
from hmac import compare_digest
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, status
from fastapi.responses import PlainTextResponse

from app.api.deps import get_job_repository
from app.core.config import settings
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.office.libreoffice import find_soffice
from app.engines.pdf import recognition
from app.schemas.health import HealthResponse

router = APIRouter()


def _check_storage_writable() -> bool:
    """Verify storage directory exists and is writable."""
    try:
        storage_root = Path(settings.STORAGE_DIR)
        storage_root.mkdir(parents=True, exist_ok=True)
        probe = storage_root / f".health_probe_{uuid4().hex[:8]}"
        probe.write_bytes(b"ok")
        probe.unlink(missing_ok=True)
        return True
    except Exception:
        return False


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Return actual operational health of the FastAPI backend and connected subsystems."""
    storage_ok = _check_storage_writable()
    std_engine = StandardPdfEngine()
    ocr_installed = bool(recognition.languages())
    converters_ok = find_soffice() is not None

    engines = {
        "pdf_core": "available" if std_engine.is_available else "unavailable",
        "ocr": "available" if ocr_installed else "not_configured",
        "converters": "available" if converters_ok else "not_configured",
        "storage": "available" if storage_ok else "unavailable",
    }

    overall_status = "healthy" if (storage_ok and std_engine.is_available) else "degraded"
    return HealthResponse(
        status=overall_status,
        version=settings.VERSION,
        engines=engines,
    )


@router.get("/health/live", summary="Liveness probe")
async def get_liveness() -> dict[str, str]:
    """Process liveness probe."""
    return {"status": "alive", "version": settings.VERSION}


@router.get("/health/ready", summary="Readiness probe")
def get_readiness() -> dict[str, object]:
    """Ready only if jobs can be accepted, stored and processed."""
    checks = {
        "storageWritable": _check_storage_writable(),
        "pdfEngineAvailable": StandardPdfEngine().is_available,
        "databaseAvailable": True,
        "workerRunning": False,
    }
    try:
        checks["workerRunning"] = get_job_repository().workers_running() > 0
    except (sqlite3.Error, OSError):
        checks["databaseAvailable"] = False

    if not all(checks.values()):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "SERVICE_UNREADY",
                "message": "Backend dependencies are not ready.",
                "details": checks,
            },
        )
    return {"status": "ready", "version": settings.VERSION, **checks}


@router.get("/metrics", summary="Numbers for monitoring", response_class=PlainTextResponse)
def get_metrics(authorization: Annotated[str, Header()] = "") -> PlainTextResponse:
    """Totals in the text format of Prometheus. Needs `METRICS_TOKEN` as a bearer token."""
    expected = f"Bearer {settings.METRICS_TOKEN}".encode()
    if not settings.METRICS_TOKEN or not compare_digest(authorization.encode(), expected):
        raise HTTPException(status.HTTP_404_NOT_FOUND, {
            "code": "NOT_FOUND", "message": "There is nothing here.",
        })
    repo = get_job_repository()
    totals = repo.totals()
    beat = totals["heartbeat"]
    lines = [
        "# TYPE startup_pdf_jobs_total counter",
        *(f'startup_pdf_jobs_total{{tool="{tool}",outcome="{outcome}"}} {count}'
          for tool, outcome, count, _ in totals["ended"]),
        "# TYPE startup_pdf_job_seconds_total counter",
        *(f'startup_pdf_job_seconds_total{{tool="{tool}",outcome="{outcome}"}} {seconds:.3f}'
          for tool, outcome, _, seconds in totals["ended"]),
    ]
    for name, value in {
        "jobs_queued": totals["queued"],
        "jobs_processing": totals["processing"],
        "oldest_queued_job_seconds": round(totals["oldest_seconds"], 3),
        "stored_bytes": totals["stored_bytes"],
        "disk_free_bytes": shutil.disk_usage(settings.STORAGE_DIR).free,
        "workers_running": repo.workers_running(),
        "worker_last_heartbeat_timestamp_seconds":
            datetime.fromisoformat(beat).timestamp() if beat else 0,
    }.items():
        lines += [f"# TYPE startup_pdf_{name} gauge", f"startup_pdf_{name} {value}"]
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")
