"""FastAPI Endpoints for Document Intelligence, AcroForm Inspection & Metadata Editing."""

from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.api.deps import (
    apply_processing_rate_limit,
    get_authorized_document_bytes,
    get_job_repository,
    get_optional_user,
    get_rate_limiter,
    get_storage,
)
from app.core.config import settings
from app.core.logging import logger
from app.core.rate_limiter import RateLimiter
from app.db.job_repository import JobRepository
from app.engines.editing.editor import PdfEditError, PdfEditingEngine
from app.engines.forms.acroform import PdfFormEngine, PdfFormError
from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.intelligence.metadata import PdfMetadataService
from app.engines.intelligence.validator import PdfValidationService
from app.engines.pdf_utils import PdfStructureError
from app.schemas.document import (
    DocumentFileRequest,
    DocumentInspectionResponse,
    DocumentValidationResponse,
    FormFieldSchema,
    FormInspectionResponse,
    MetadataUpdateRequest,
    MetadataUpdateResponse,
    PageAnalysisSchema,
    ValidationCheckSchema,
)
from app.schemas.error import ErrorResponse
from app.storage.interface import FileStorage

router = APIRouter()


def _get_document_bytes(file_id: UUID, storage: FileStorage) -> bytes:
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
    "/documents/inspect",
    response_model=DocumentInspectionResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Malformed PDF or structural parsing error"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Deep document intelligence inspection",
    description=(
        "Performs comprehensive structural inspection of metadata, embedded fonts, images, "
        "annotations, AcroForm fields, encryption status, and page-level text heuristics."
    ),
)
async def inspect_document(
    request: DocumentFileRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> DocumentInspectionResponse:
    apply_processing_rate_limit(http_request, "documents", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    try:
        insp = PdfDocumentInspectionService.inspect(content)
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document structure error: {err}",
        ) from err

    pages = [
        PageAnalysisSchema(
            pageNumber=p.pageNumber,
            width=p.width,
            height=p.height,
            effectiveWidth=p.effectiveWidth,
            effectiveHeight=p.effectiveHeight,
            rotation=p.rotation,
            hasExtractableText=p.hasExtractableText,
            estimatedTextCharacters=p.estimatedTextCharacters,
            estimatedTextLines=p.estimatedTextLines,
            imageCount=p.imageCount,
            hasImages=p.hasImages,
            annotationCount=p.annotationCount,
            formFieldCount=p.formFieldCount,
            appearsScanned=p.appearsScanned,
            needsOcr=p.needsOcr,
            analysisMethod=p.analysisMethod,
        )
        for p in insp.pages
    ]

    return DocumentInspectionResponse(
        fileId=request.fileId,
        pdfVersion=insp.pdfVersion,
        fileSizeBytes=insp.fileSizeBytes,
        pageCount=insp.pageCount,
        isEncrypted=insp.isEncrypted,
        metadata=insp.metadata,
        embeddedFonts=insp.embeddedFonts,
        embeddedImageCount=insp.embeddedImageCount,
        annotationCount=insp.annotationCount,
        annotationsSummary=insp.annotationsSummary,
        hasAcroForm=insp.hasAcroForm,
        hasXfa=insp.hasXfa,
        formFieldCount=insp.formFieldCount,
        hasExtractableText=insp.hasExtractableText,
        scannedPagesCount=insp.scannedPagesCount,
        needsOcr=insp.needsOcr,
        pages=pages,
        warnings=insp.warnings,
    )


@router.post(
    "/documents/validate",
    response_model=DocumentValidationResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid file or validation execution error"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Validate document structure and conformance",
    description=(
        "Executes structural sanity and integrity verification checks (header, indirect objects, "
        "catalog, pages tree, strictly positive MediaBoxes, %%EOF marker, re-parseability)."
    ),
)
async def validate_document(
    request: DocumentFileRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> DocumentValidationResponse:
    apply_processing_rate_limit(http_request, "documents", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    report = PdfValidationService.validate(content)

    checks = [
        ValidationCheckSchema(name=c.name, passed=c.passed, message=c.message)
        for c in report.checks
    ]

    return DocumentValidationResponse(
        fileId=request.fileId,
        isValid=report.isValid,
        validationScope=report.validationScope,
        pageCount=report.pageCount,
        fileSizeBytes=report.fileSizeBytes,
        isEncrypted=report.isEncrypted,
        hasAcroForm=report.hasAcroForm,
        formFieldCount=report.formFieldCount,
        annotationCount=report.annotationCount,
        checks=checks,
        errors=report.errors,
        warnings=report.warnings,
    )


@router.post(
    "/documents/forms/inspect",
    response_model=FormInspectionResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Form extraction failed or malformed syntax"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Detect and inspect AcroForm fields",
    description=(
        "Discovers AcroForm interactive fields (text, checkbox, radio, dropdown, list), "
        "inherited properties, options, flags, and detects unsupported XFA forms."
    ),
)
async def inspect_forms(
    request: DocumentFileRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> FormInspectionResponse:
    apply_processing_rate_limit(http_request, "documents", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    try:
        res = PdfFormEngine.inspect_forms(content)
    except PdfFormError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Form inspection failed: {err}",
        ) from err
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PDF structure error: {err}",
        ) from err

    fields = [
        FormFieldSchema(
            name=f.name,
            fieldType=f.fieldType,
            value=f.value,
            defaultValue=f.defaultValue,
            readOnly=f.readOnly,
            required=f.required,
            multiline=f.multiline,
            options=f.options,
            page=f.page,
            rect=f.rect,
            objectId=f.objectId,
        )
        for f in res.fields
    ]

    return FormInspectionResponse(
        fileId=request.fileId,
        hasAcroForm=res.hasAcroForm,
        hasXfa=res.hasXfa,
        pageCount=res.pageCount,
        fieldCount=res.fieldCount,
        fields=fields,
        warnings=res.warnings,
    )


@router.post(
    "/documents/metadata",
    response_model=MetadataUpdateResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid metadata or unmodifiable document"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Inspect and update PDF document metadata",
    description=(
        "Safely updates Title, Author, Subject, and Keywords in the PDF /Info dictionary while "
        "strictly preserving all other metadata attributes and non-destructive source immutability."
    ),
)
async def update_metadata(
    request: MetadataUpdateRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> MetadataUpdateResponse:
    caller_id = apply_processing_rate_limit(http_request, "documents", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    try:
        res = PdfMetadataService.update_metadata(
            content,
            title=request.title,
            author=request.author,
            subject=request.subject,
            keywords=request.keywords,
        )
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Metadata update failed: {err}",
        ) from err

    out_id = uuid4()
    storage.save_output(
        file_id=out_id,
        filename="metadata_updated.pdf",
        content=res.outputBytes,
        content_type="application/pdf",
        ttl_minutes=settings.FILE_RETENTION_MINUTES,
    )
    repo.record_file_owner(out_id, caller_id, "output")

    download_url = f"{settings.API_V1_STR}/jobs/{out_id}/download"
    logger.info("Updated metadata for document %s -> output %s", request.fileId, out_id)

    return MetadataUpdateResponse(
        outputFileId=out_id,
        filename="metadata_updated.pdf",
        downloadUrl=download_url,
        pageCount=res.pageCount,
        previousMetadata=res.previousMetadata,
        updatedMetadata=res.updatedMetadata,
    )


@router.get(
    "/documents/edit/capabilities",
    summary="Inspect page editing capabilities and limitations",
    description=(
        "Returns capability-aware analysis for a page, clarifying whether text reflow is supported "
        "(never on compiled PDFs), whether exact text replace is feasible, and overlay readiness."
    ),
)
async def get_editing_capabilities(
    file_id: UUID = Query(..., alias="fileId"),
    page_number: int = Query(1, alias="pageNumber", ge=1),
    storage: FileStorage = Depends(get_storage),
) -> dict[str, Any]:
    content = _get_document_bytes(file_id, storage)
    try:
        return PdfEditingEngine.assess_editability(content, page_number)
    except PdfEditError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Editing inspection failed: {err}",
        ) from err
    except PdfStructureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PDF structure error: {err}",
        ) from err
