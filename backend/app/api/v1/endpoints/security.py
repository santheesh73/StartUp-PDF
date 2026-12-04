"""FastAPI Endpoints for Advanced PDF Security & Permissions Inspection."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import (
    apply_processing_rate_limit,
    get_authorized_document_bytes,
    get_job_repository,
    get_optional_user,
    get_rate_limiter,
    get_storage,
)
from app.core.rate_limiter import RateLimiter
from app.db.job_repository import JobRepository
from app.engines.security.inspection import (
    PdfSecurityInspectionEngine,
    SecurityInspectionError,
)
from app.schemas.document import DocumentFileRequest
from app.schemas.error import ErrorResponse
from app.schemas.security import (
    ActiveContentIndicatorsSchema,
    DecodedPermissionsSchema,
    DocumentSecurityInspectionResponse,
    SecurityRiskIndicatorSchema,
    SignatureVerificationItem,
)
from app.storage.interface import FileStorage

router = APIRouter()
logger = logging.getLogger("startup_pdf.api.security_inspection")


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
    "/documents/security/inspect",
    response_model=DocumentSecurityInspectionResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Failed to inspect security or corrupted PDF"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Deep inspection of document security, permissions, and active content",
    description=(
        "Performs in-depth analysis of encryption algorithms, /P permissions masks, "
        "cryptographic digital signatures, and active content indicators (JavaScript, "
        "Launch actions, embedded files, and external URIs) WITHOUT EXECUTING ACTIVE CONTENT."
    ),
)
async def inspect_document_security(
    request: DocumentFileRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> DocumentSecurityInspectionResponse:
    apply_processing_rate_limit(http_request, "security", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)

    try:
        report = PdfSecurityInspectionEngine.inspect_security(content)
    except SecurityInspectionError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Security inspection failed: {err}",
        ) from err

    perms_schema = DecodedPermissionsSchema(
        canPrint=report.permissions.canPrint,
        canModify=report.permissions.canModify,
        canCopy=report.permissions.canCopy,
        canAnnotate=report.permissions.canAnnotate,
        canFillForms=report.permissions.canFillForms,
        canExtractAccessibility=report.permissions.canExtractAccessibility,
        canAssemble=report.permissions.canAssemble,
        canPrintHighQuality=report.permissions.canPrintHighQuality,
    )

    sigs_schema = [
        SignatureVerificationItem(
            signatureId=s.signatureId,
            signerName=s.signerName,
            signingTime=s.signingTime,
            reason=s.reason,
            location=s.location,
            isValid=s.isValid,
            isTampered=s.isTampered,
            certExpired=s.certExpired,
            certSubject=s.certSubject,
            certIssuer=s.certIssuer,
            byteRange=s.byteRange,
            totalFileSize=s.totalFileSize,
            hasPostSignatureModifications=s.hasPostSignatureModifications,
            error=s.error,
        )
        for s in report.signatures
    ]

    active_schema = ActiveContentIndicatorsSchema(
        hasJavascript=report.activeContent.hasJavascript,
        javascriptActionCount=report.activeContent.javascriptActionCount,
        hasLaunchActions=report.activeContent.hasLaunchActions,
        launchActionCount=report.activeContent.launchActionCount,
        hasEmbeddedFiles=report.activeContent.hasEmbeddedFiles,
        embeddedFileCount=report.activeContent.embeddedFileCount,
        hasExternalUris=report.activeContent.hasExternalUris,
        externalUriCount=report.activeContent.externalUriCount,
        externalUris=report.activeContent.externalUris,
        hasOpenAction=report.activeContent.hasOpenAction,
    )

    risks_schema = [
        SecurityRiskIndicatorSchema(
            severity=r.severity,
            title=r.title,
            description=r.description,
        )
        for r in report.riskIndicators
    ]

    return DocumentSecurityInspectionResponse(
        fileId=request.fileId,
        isEncrypted=report.isEncrypted,
        encryptionAlgorithm=report.encryptionAlgorithm,
        keyLengthBits=report.keyLengthBits,
        permissions=perms_schema,
        totalSignatures=report.totalSignatures,
        signatures=sigs_schema,
        activeContent=active_schema,
        riskIndicators=risks_schema,
        isSafeVerdict=report.isSafeVerdict,
        summary=report.summary,
    )
