from fastapi import APIRouter
from app.core.config import settings
from app.engines.adapters.baseline_engine import BaselinePdfEngine
from app.schemas.health import HealthResponse

router = APIRouter()
baseline_engine = BaselinePdfEngine()


@router.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    """Return actual operational health of the FastAPI backend and connected subsystems."""
    engine_status = "available" if baseline_engine.is_available else "under_evaluation"

    return HealthResponse(
        status="healthy",
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        engines={
            "pdf_core": engine_status,
            "ocr": "not_configured",
            "converters": "not_configured",
        },
    )
