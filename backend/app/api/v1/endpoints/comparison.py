"""FastAPI Endpoints for Dual-Document Difference Comparison."""

from __future__ import annotations

import logging
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import (
    apply_processing_rate_limit,
    get_authorized_document_bytes,
    get_job_repository,
    get_optional_user,
    get_rate_limiter,
    get_storage,
)
from app.core.config import settings
from app.core.rate_limiter import RateLimiter
from app.db.job_repository import JobRepository
from app.engines.security.comparison import (
    ComparisonError,
    PdfComparisonEngine,
)
from app.schemas.error import ErrorResponse
from app.schemas.security import (
    DimensionDiffSchema,
    DocumentComparisonRequest,
    DocumentComparisonResponse,
    PageComparisonSchema,
    TextDiffChunkSchema,
)
from app.storage.interface import FileStorage

router = APIRouter()
logger = logging.getLogger("startup_pdf.api.comparison")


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
    "/documents/compare",
    response_model=DocumentComparisonResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Comparison failed or malformed PDF"},
        404: {"model": ErrorResponse, "description": "One or both input files not found"},
    },
    summary="Compare two PDF documents for structural and text differences",
    description=(
        "Executes side-by-side comparison between original and revised PDF documents. "
        "Extracts line-by-line text differences, page geometry shifts, image changes, "
        "and generates a downloadable report."
    ),
)
async def compare_documents(
    request: DocumentComparisonRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> DocumentComparisonResponse:
    caller_id = apply_processing_rate_limit(http_request, "comparison", limiter, current_user)
    content1 = get_authorized_document_bytes(request.doc1FileId, storage, repo, current_user)
    content2 = get_authorized_document_bytes(request.doc2FileId, storage, repo, current_user)

    try:
        report = PdfComparisonEngine.compare_documents(
            content1,
            content2,
            doc1_filename=request.doc1Filename,
            doc2_filename=request.doc2Filename,
        )
        report_pdf = PdfComparisonEngine.generate_report_pdf(report)
    except ComparisonError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document comparison failed: {err}",
        ) from err

    report_id = uuid4()
    storage.save_output(
        file_id=report_id,
        filename=f"comparison_report_{report.doc1Filename}.pdf",
        content=report_pdf,
        content_type="application/pdf",
        ttl_minutes=settings.FILE_RETENTION_MINUTES,
    )
    repo.record_file_owner(report_id, caller_id, "output")

    download_url = f"{settings.API_V1_STR}/jobs/{report_id}/download"

    pages_schemas: list[PageComparisonSchema] = []
    for p in report.pages:
        dim_schema = DimensionDiffSchema(
            hasDimensionChange=p.dimensionDiff.hasDimensionChange,
            doc1Width=p.dimensionDiff.doc1Width,
            doc1Height=p.dimensionDiff.doc1Height,
            doc2Width=p.dimensionDiff.doc2Width,
            doc2Height=p.dimensionDiff.doc2Height,
            doc1Rotation=p.dimensionDiff.doc1Rotation,
            doc2Rotation=p.dimensionDiff.doc2Rotation,
            deltaWidth=p.dimensionDiff.deltaWidth,
            deltaHeight=p.dimensionDiff.deltaHeight,
        )
        diff_chunks = [
            TextDiffChunkSchema(
                diffType=c.diffType,
                oldText=c.oldText,
                newText=c.newText,
                lineIndex=c.lineIndex,
            )
            for c in p.textDiffs
        ]
        pages_schemas.append(PageComparisonSchema(
            pageNumberDoc1=p.pageNumberDoc1,
            pageNumberDoc2=p.pageNumberDoc2,
            status=p.status,
            similarityPercent=p.similarityPercent,
            textDifferencesCount=p.textDifferencesCount,
            textDiffs=diff_chunks,
            dimensionDiff=dim_schema,
            hasImageCountChange=p.hasImageCountChange,
            doc1ImageCount=p.doc1ImageCount,
            doc2ImageCount=p.doc2ImageCount,
        ))

    return DocumentComparisonResponse(
        doc1FileId=request.doc1FileId,
        doc2FileId=request.doc2FileId,
        doc1Filename=request.doc1Filename,
        doc2Filename=request.doc2Filename,
        doc1PageCount=report.doc1PageCount,
        doc2PageCount=report.doc2PageCount,
        doc1SizeBytes=report.doc1SizeBytes,
        doc2SizeBytes=report.doc2SizeBytes,
        identicalPagesCount=report.identicalPagesCount,
        modifiedPagesCount=report.modifiedPagesCount,
        addedPagesCount=report.addedPagesCount,
        removedPagesCount=report.removedPagesCount,
        overallSimilarityPercent=report.overallSimilarityPercent,
        pages=pages_schemas,
        metadataDiffs=report.metadataDiffs,
        summary=report.summary,
        reportFileId=report_id,
        reportDownloadUrl=download_url,
    )
