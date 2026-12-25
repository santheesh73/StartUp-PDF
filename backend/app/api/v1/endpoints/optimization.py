"""FastAPI REST Endpoints for Advanced Optimization, Archiving & Accessibility."""

from fastapi import APIRouter, Depends, Request

from app.api.deps import (
    apply_processing_rate_limit,
    get_authorized_document_bytes,
    get_job_repository,
    get_optional_user,
    get_rate_limiter,
    get_storage,
    isolated,
    store_output,
)
from app.core.rate_limiter import RateLimiter
from app.db.job_repository import JobRepository
from app.engines.optimization import (
    PdfAccessibilityEngine,
    PdfArchivalEngine,
    PdfAValidator,
    PdfCompressionEngine,
    PdfOptimizationAnalysisEngine,
)
from app.schemas.error import ErrorResponse
from app.schemas.optimization import (
    AccessibilityInspectionRequest,
    AccessibilityInspectionResponse,
    AccessibilityRemediationRequest,
    AccessibilityRemediationResponse,
    CompressionRequest,
    CompressionResponse,
    OptimizationAnalysisRequest,
    OptimizationAnalysisResponse,
    PdfAConversionRequest,
    PdfAConversionResponse,
    PdfAValidationReport,
    PdfAValidationRequest,
)
from app.storage.interface import FileStorage

router = APIRouter()


@router.post(
    "/optimization/analyze",
    response_model=OptimizationAnalysisResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Malformed PDF syntax"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Analyze PDF optimization opportunities",
    description="Factual analysis of streams, embedded images, fonts, metadata, and signatures.",
)
async def analyze_optimization(
    request: OptimizationAnalysisRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> OptimizationAnalysisResponse:
    apply_processing_rate_limit(http_request, "optimization", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    res = await isolated(PdfOptimizationAnalysisEngine.analyze, content)
    res.fileId = request.fileId
    return res


@router.post(
    "/optimization/compress",
    response_model=CompressionResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Compression processing failure"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Compress PDF document using profile-aware optimization",
    description=(
        "Stream recompression, image downsampling, orphan object cleanup, "
        "and signature preservation."
    ),
)
async def compress_pdf(
    request: CompressionRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> CompressionResponse:
    caller_id = apply_processing_rate_limit(http_request, "optimization", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    meta = storage.get_metadata(request.fileId)
    orig_name = meta.filename if meta else "document.pdf"

    opt_bytes, report = await isolated(
        PdfCompressionEngine.compress, content, request.parameters
    )

    out_filename = f"{orig_name.rsplit('.', 1)[0]}_compressed.pdf"
    out_file_id = store_output(
        storage, repo, caller_id, request.fileId, out_filename, opt_bytes
    ).file_id

    return CompressionResponse(
        outputFileId=out_file_id,
        filename=out_filename,
        report=report,
    )


@router.post(
    "/optimization/pdfa/convert",
    response_model=PdfAConversionResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Archival transformation failure"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Convert PDF to ISO 19005 Archival Standard (PDF/A)",
    description=(
        "Converts to PDF/A-1b, PDF/A-2b, or PDF/A-3b, embedding OutputIntents and XMP metadata."
    ),
)
async def convert_pdfa(
    request: PdfAConversionRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> PdfAConversionResponse:
    caller_id = apply_processing_rate_limit(http_request, "optimization", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    meta = storage.get_metadata(request.fileId)
    orig_name = meta.filename if meta else "document.pdf"

    pdfa_bytes, report, warnings = await isolated(
        PdfArchivalEngine.convert_to_pdfa, content, request.conformanceLevel
    )

    out_filename = f"{orig_name.rsplit('.', 1)[0]}_pdfa.pdf"
    out_file_id = store_output(
        storage, repo, caller_id, request.fileId, out_filename, pdfa_bytes
    ).file_id

    return PdfAConversionResponse(
        outputFileId=out_file_id,
        filename=out_filename,
        conformanceLevel=request.conformanceLevel.value,
        validation=report,
        warnings=warnings,
    )


@router.post(
    "/optimization/pdfa/validate",
    response_model=PdfAValidationReport,
    responses={
        400: {"model": ErrorResponse, "description": "Malformed PDF syntax"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Validate document against ISO 19005 PDF/A rules",
    description=(
        "Rule-by-rule evaluation of OutputIntents, XMP metadata, font embedding, and encryption."
    ),
)
async def validate_pdfa(
    request: PdfAValidationRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> PdfAValidationReport:
    apply_processing_rate_limit(http_request, "optimization", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    return await isolated(PdfAValidator.validate, content, request.conformanceLevel)


@router.post(
    "/optimization/accessibility/inspect",
    response_model=AccessibilityInspectionResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Malformed PDF syntax"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Inspect PDF accessibility conformance",
    description=(
        "Audits Tagged PDF status, title, language, headings, image alt text, and form tooltips."
    ),
)
async def inspect_accessibility(
    request: AccessibilityInspectionRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> AccessibilityInspectionResponse:
    apply_processing_rate_limit(http_request, "optimization", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    res = await isolated(PdfAccessibilityEngine.inspect, content)
    res.fileId = request.fileId
    return res


@router.post(
    "/optimization/accessibility/remediate",
    response_model=AccessibilityRemediationResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Remediation transformation failure"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Apply non-destructive accessibility remediations",
    description=(
        "Sets document Title, natural language (/Lang), form field tooltips (/TU), and image /Alt."
    ),
)
async def remediate_accessibility(
    request: AccessibilityRemediationRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> AccessibilityRemediationResponse:
    caller_id = apply_processing_rate_limit(http_request, "optimization", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    meta = storage.get_metadata(request.fileId)
    orig_name = meta.filename if meta else "document.pdf"

    remediated_bytes, applied, updated = await isolated(
        PdfAccessibilityEngine.remediate,
        content, request.title, request.language, request.formFieldLabels, request.imageAltTexts,
    )

    out_filename = f"{orig_name.rsplit('.', 1)[0]}_accessible.pdf"
    out_file_id = store_output(
        storage, repo, caller_id, request.fileId, out_filename, remediated_bytes
    ).file_id

    return AccessibilityRemediationResponse(
        outputFileId=out_file_id,
        filename=out_filename,
        appliedRemediations=applied,
        updatedProperties=updated,
    )
