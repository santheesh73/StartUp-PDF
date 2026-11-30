"""FastAPI REST Endpoints for Advanced Optimization, Archiving & Accessibility."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_storage
from app.core.config import settings
from app.engines.optimization import (
    PdfAccessibilityEngine,
    PdfArchivalEngine,
    PdfAValidator,
    PdfCompressionEngine,
    PdfOptimizationAnalysisEngine,
)
from app.engines.pdf_utils import PdfStructureError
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


def _get_document_bytes(file_id: UUID, storage: FileStorage) -> bytes:
    """Retrieve raw PDF content from ephemeral storage or raise 404."""
    meta = storage.get_metadata(file_id)
    if not meta or meta.is_expired:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with fileId '{file_id}' not found or has expired.",
        )
    try:
        return storage.read_bytes(file_id)
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Storage artifact for fileId '{file_id}' missing.",
        ) from err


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
    storage: FileStorage = Depends(get_storage),
) -> OptimizationAnalysisResponse:
    content = _get_document_bytes(request.fileId, storage)
    try:
        res = PdfOptimizationAnalysisEngine.analyze(content)
        res.fileId = request.fileId
        return res
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document structural error: {err}",
        ) from err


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
    storage: FileStorage = Depends(get_storage),
) -> CompressionResponse:
    content = _get_document_bytes(request.fileId, storage)
    meta = storage.get_metadata(request.fileId)
    orig_name = meta.filename if meta else "document.pdf"

    try:
        opt_bytes, report = PdfCompressionEngine.compress(content, request.parameters)
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PDF compression failed: {err}",
        ) from err

    out_file_id = uuid4()
    out_filename = f"{orig_name.rsplit('.', 1)[0]}_compressed.pdf"
    storage.save_output(
        file_id=out_file_id,
        filename=out_filename,
        content=opt_bytes,
        content_type="application/pdf",
        ttl_minutes=settings.FILE_RETENTION_MINUTES,
    )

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
    storage: FileStorage = Depends(get_storage),
) -> PdfAConversionResponse:
    content = _get_document_bytes(request.fileId, storage)
    meta = storage.get_metadata(request.fileId)
    orig_name = meta.filename if meta else "document.pdf"

    try:
        pdfa_bytes, report, warnings = PdfArchivalEngine.convert_to_pdfa(
            content, conformance_level=request.conformanceLevel
        )
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PDF/A conversion failed: {err}",
        ) from err

    out_file_id = uuid4()
    out_filename = f"{orig_name.rsplit('.', 1)[0]}_pdfa.pdf"
    storage.save_output(
        file_id=out_file_id,
        filename=out_filename,
        content=pdfa_bytes,
        content_type="application/pdf",
        ttl_minutes=settings.FILE_RETENTION_MINUTES,
    )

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
    storage: FileStorage = Depends(get_storage),
) -> PdfAValidationReport:
    content = _get_document_bytes(request.fileId, storage)
    return PdfAValidator.validate(content, target_level=request.conformanceLevel)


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
    storage: FileStorage = Depends(get_storage),
) -> AccessibilityInspectionResponse:
    content = _get_document_bytes(request.fileId, storage)
    try:
        res = PdfAccessibilityEngine.inspect(content)
        res.fileId = request.fileId
        return res
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Accessibility inspection failed: {err}",
        ) from err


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
    storage: FileStorage = Depends(get_storage),
) -> AccessibilityRemediationResponse:
    content = _get_document_bytes(request.fileId, storage)
    meta = storage.get_metadata(request.fileId)
    orig_name = meta.filename if meta else "document.pdf"

    try:
        remediated_bytes, applied, updated = PdfAccessibilityEngine.remediate(
            content,
            title=request.title,
            language=request.language,
            form_field_labels=request.formFieldLabels,
            image_alt_texts=request.imageAltTexts,
        )
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Accessibility remediation failed: {err}",
        ) from err

    out_file_id = uuid4()
    out_filename = f"{orig_name.rsplit('.', 1)[0]}_accessible.pdf"
    storage.save_output(
        file_id=out_file_id,
        filename=out_filename,
        content=remediated_bytes,
        content_type="application/pdf",
        ttl_minutes=settings.FILE_RETENTION_MINUTES,
    )

    return AccessibilityRemediationResponse(
        outputFileId=out_file_id,
        filename=out_filename,
        appliedRemediations=applied,
        updatedProperties=updated,
    )
