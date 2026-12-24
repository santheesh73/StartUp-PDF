from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.conversion import libreoffice
from app.engines.conversion.manager import conversion_manager
from app.engines.security.ocr import OcrEngineAdapter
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
async def get_health() -> HealthResponse:
    """Return actual operational health of the FastAPI backend and connected subsystems."""
    storage_ok = _check_storage_writable()
    std_engine = StandardPdfEngine()
    ocr_installed = OcrEngineAdapter.is_engine_installed()
    converters_ok = conversion_manager.supports_tool("jpg-to-pdf")

    engines = {
        "pdf_core": "available" if std_engine.is_available else "unavailable",
        "ocr": "available" if ocr_installed else "not_configured",
        "converters": "available" if converters_ok else "unavailable",
        # Without LibreOffice, Office-to-PDF falls back to a text-only approximation.
        "office_to_pdf": "available" if libreoffice.is_available() else "not_configured",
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
async def get_readiness() -> dict[str, object]:
    """Readiness probe verifying storage writability and core PDF engine availability."""
    storage_ok = _check_storage_writable()
    std_engine = StandardPdfEngine()

    if not storage_ok or not std_engine.is_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "SERVICE_UNREADY",
                "message": "Backend dependencies are not ready.",
                "details": {
                    "storageWritable": storage_ok,
                    "pdfEngineAvailable": std_engine.is_available,
                },
            },
        )

    return {
        "status": "ready",
        "version": settings.VERSION,
        "storageWritable": storage_ok,
        "pdfEngineAvailable": std_engine.is_available,
    }
