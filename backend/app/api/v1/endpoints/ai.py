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
    AiConsentRequiredError,
    AiProviderUnavailableError,
    BaseAiProvider,
    extract_ai_input,
    get_ai_provider,
    require_consent,
)
from app.engines.pdf.document import ToolError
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
    targetLanguage: str = Field(..., min_length=2, max_length=64)


async def _extract(pdf_bytes: bytes, consent: bool) -> tuple[str, int]:
    require_consent(consent)
    return await isolated(extract_ai_input, pdf_bytes)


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

    try:
        provider = _get_provider_dep()
        pdf_bytes = storage.read_bytes(payload.fileId)
        text, page_count = await _extract(pdf_bytes, payload.userConsent)
        summary = await provider.summarize(text, max_words=payload.maxWords)
        return {
            "toolId": "ai-summarizer",
            "provider": provider.provider_name,
            "pageCount": page_count,
            "summary": summary,
            "privacyNotice": "Document text was processed ephemerally without server retention.",
        }
    except AiConsentRequiredError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "CONSENT_REQUIRED", "message": str(err)},
        ) from err
    except AiProviderUnavailableError as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "AI_PROVIDER_UNAVAILABLE", "message": str(err)},
        ) from err
    except ToolError:
        raise
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "BAD_REQUEST", "message": str(err)},
        ) from err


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

    try:
        provider = _get_provider_dep()
        pdf_bytes = storage.read_bytes(payload.fileId)
        text, page_count = await _extract(pdf_bytes, payload.userConsent)
        translated = await provider.translate(text, target_language=payload.targetLanguage)
        return {
            "toolId": "translate-pdf",
            "provider": provider.provider_name,
            "targetLanguage": payload.targetLanguage,
            "pageCount": page_count,
            "translatedText": translated,
            "limitations": "Formatting/layout is not preserved in plain-text AI translation.",
        }
    except AiConsentRequiredError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "CONSENT_REQUIRED", "message": str(err)},
        ) from err
    except AiProviderUnavailableError as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "AI_PROVIDER_UNAVAILABLE", "message": str(err)},
        ) from err
    except ToolError:
        raise
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "BAD_REQUEST", "message": str(err)},
        ) from err
