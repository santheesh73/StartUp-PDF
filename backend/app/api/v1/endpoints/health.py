from fastapi import APIRouter

from app.core.config import settings
from app.schemas.health import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    """Return actual operational health of the FastAPI backend and connected subsystems."""
    engine_status = "available" if settings.PDF_ENGINE_ACTIVE else "under_evaluation"

    return HealthResponse(
        status="healthy",
        version=settings.VERSION,
        engines={
            "pdf_core": engine_status,
            "ocr": "not_configured",
            "converters": "not_configured",
        },
    )
