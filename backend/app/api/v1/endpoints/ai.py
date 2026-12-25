"""AI Summarizer & Translate PDF API endpoints with explicit consent & provider checks."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.deps import (
    enforce_resource_ownership,
    get_job_repository,
    get_optional_user,
    get_rate_limiter,
    get_storage,
    isolated,
)
from app.core.config import settings
from app.core.rate_limiter import RateLimiter, client_rate_key
from app.db.job_repository import JobRepository
from app.engines.intelligence.ai_provider import (
    BaseAiProvider,
    get_ai_provider,
    page_texts,
    require_consent,
    summarize_pages,
    translate_pages,
)
from app.schemas.error import ErrorResponse
from app.storage.interface import FileStorage

router = APIRouter()


class AiSummarizeRequest(BaseModel):
    fileId: UUID
    userConsent: bool = Field(..., description="Explicit consent to transmit text to AI provider")
    maxWords: int = Field(default=250, ge=50, le=1000)


class AiTranslateRequest(BaseModel):
    fileId: UUID
    userConsent: bool = Field(..., description="Explicit consent to transmit text to AI provider")
    targetLanguage: str = Field(..., max_length=64, pattern=r"^[A-Za-z][A-Za-z ()-]+$")


def _get_provider_dep() -> BaseAiProvider:
    return get_ai_provider()


@router.post(
    "/ai/summarize",
    responses={
        400: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Summarize PDF text using configured AI provider",
)
async def summarize_pdf(
    payload: AiSummarizeRequest,
    request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> dict[str, object]:
    caller_id = str(current_user["sub"]) if current_user and "sub" in current_user else None
    limiter.check(client_rate_key(request, "ai", caller_id), settings.RATE_LIMIT_AI_PER_MIN)
    enforce_resource_ownership(repo.get_file_owner(payload.fileId), current_user)

    if not storage.get_metadata(payload.fileId):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "RESOURCE_NOT_FOUND", "message": "File not found or expired."},
        )

    provider = _get_provider_dep()
    require_consent(payload.userConsent)
    pages = await isolated(page_texts, storage.read_bytes(payload.fileId))
    summary = await summarize_pages(provider, pages, payload.maxWords)
    return {
        "toolId": "ai-summarizer",
        "provider": provider.provider_name,
        "pageCount": len(pages),
        "summary": summary,
        "privacyNotice": "The text of the document was sent to the AI provider named here.",
    }


@router.post(
    "/ai/translate",
    responses={
        400: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="Translate PDF text using configured AI provider",
)
async def translate_pdf(
    payload: AiTranslateRequest,
    request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> dict[str, object]:
    caller_id = str(current_user["sub"]) if current_user and "sub" in current_user else None
    limiter.check(client_rate_key(request, "ai", caller_id), settings.RATE_LIMIT_AI_PER_MIN)
    enforce_resource_ownership(repo.get_file_owner(payload.fileId), current_user)

    if not storage.get_metadata(payload.fileId):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "RESOURCE_NOT_FOUND", "message": "File not found or expired."},
        )

    provider = _get_provider_dep()
    require_consent(payload.userConsent)
    pages = await isolated(page_texts, storage.read_bytes(payload.fileId))
    translated = "\n\n".join(await translate_pages(provider, pages, payload.targetLanguage))
    return {
        "toolId": "translate-pdf",
        "provider": provider.provider_name,
        "targetLanguage": payload.targetLanguage,
        "pageCount": len(pages),
        "translatedText": translated,
        "limitations": "The layout is not kept.",
    }
