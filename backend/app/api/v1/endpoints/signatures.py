"""FastAPI Endpoints for Digital Signatures and Signature Verification."""

from __future__ import annotations

import base64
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
from app.engines.security.signatures import (
    DigitalSignatureOptions,
    PdfSignatureEngine,
    SignatureError,
    VisualSignatureOptions,
)
from app.schemas.document import DocumentFileRequest
from app.schemas.error import ErrorResponse
from app.schemas.security import (
    DigitalSignatureRequest,
    SignatureResponse,
    SignatureVerificationItem,
    SignatureVerificationResponse,
)
from app.storage.interface import FileStorage

router = APIRouter()
logger = logging.getLogger("startup_pdf.api.signatures")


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
    "/signatures/verify",
    response_model=SignatureVerificationResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Failed to parse signature or invalid syntax"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Cryptographically verify digital signatures in a PDF",
    description=(
        "Parses /Type /Sig dictionaries, validates /ByteRange boundaries, recalculates SHA-256 "
        "document digest, checks certificate validity dates, and flags tampering."
    ),
)
async def verify_document_signatures(
    request: DocumentFileRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> SignatureVerificationResponse:
    apply_processing_rate_limit(http_request, "signatures", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)
    try:
        report = PdfSignatureEngine.verify_signatures(content)
    except SignatureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Signature verification failed: {err}",
        ) from err

    items = [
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

    return SignatureVerificationResponse(
        fileId=request.fileId,
        totalSignatures=report.totalSignatures,
        signatures=items,
        hasValidSignatures=report.hasValidSignatures,
        hasTamperedSignatures=report.hasTamperedSignatures,
        hasExpiredCertificates=report.hasExpiredCertificates,
    )


@router.post(
    "/signatures/sign",
    response_model=SignatureResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Signing failed or invalid credentials"},
        404: {"model": ErrorResponse, "description": "File not found or expired"},
    },
    summary="Apply visual electronic or cryptographic digital signature",
    description=(
        "Applies either a visual signature mark or a genuine ISO 32000-1 §12.8 detached PKCS#7 "
        "digital signature with X.509 certificate embedding and incremental update preservation."
    ),
)
async def sign_document(
    request: DigitalSignatureRequest,
    http_request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> SignatureResponse:
    caller_id = apply_processing_rate_limit(http_request, "signatures", limiter, current_user)
    content = get_authorized_document_bytes(request.fileId, storage, repo, current_user)

    vis_opts = None
    if request.visualSignature:
        img_bytes = None
        if request.visualSignature.imageBase64:
            b64_str = request.visualSignature.imageBase64
            if "," in b64_str:
                b64_str = b64_str.split(",", 1)[1]
            try:
                img_bytes = base64.b64decode(b64_str)
            except Exception:
                pass
        vis_opts = VisualSignatureOptions(
            pageNumber=request.visualSignature.pageNumber,
            x=request.visualSignature.x,
            y=request.visualSignature.y,
            width=request.visualSignature.width,
            height=request.visualSignature.height,
            signatureType=request.visualSignature.signatureType,
            signerName=request.visualSignature.signerName,
            imageBytes=img_bytes,
        )

    is_digital = bool(request.certPem and request.keyPem) or request.reason is not None

    try:
        if is_digital:
            dig_opts = DigitalSignatureOptions(
                signerName=request.signerName,
                reason=request.reason,
                location=request.location,
                contactInfo=request.contactInfo,
                certPemOrDer=request.certPem.encode("utf-8") if request.certPem else None,
                keyPemOrDer=request.keyPem.encode("utf-8") if request.keyPem else None,
                keyPassword=request.keyPassword,
                visualSignature=vis_opts,
            )
            output_bytes = PdfSignatureEngine.sign_digitally(content, dig_opts)
            mode = "digital"
        else:
            if not vis_opts:
                vis_opts = VisualSignatureOptions(signerName=request.signerName)
            output_bytes = PdfSignatureEngine.sign_visually(content, vis_opts)
            mode = "visual"
    except SignatureError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Signing failed: {err}",
        ) from err

    out_id = uuid4()
    filename = "signed_document.pdf"
    storage.save_output(
        file_id=out_id,
        filename=filename,
        content=output_bytes,
        content_type="application/pdf",
        ttl_minutes=settings.FILE_RETENTION_MINUTES,
    )
    repo.record_file_owner(out_id, caller_id, "output")

    download_url = f"{settings.API_V1_STR}/jobs/{out_id}/download"
    return SignatureResponse(
        outputFileId=out_id,
        filename=filename,
        downloadUrl=download_url,
        signingMode=mode,
        isDigitallySigned=is_digital,
        outputSizeBytes=len(output_bytes),
    )


@router.get(
    "/signatures/certificate/self-signed",
    summary="Generate an ephemeral test X.509 certificate and private key",
    description=(
        "Generates an in-memory 2048-bit RSA keypair and X.509 test certificate "
        "for evaluation signing."
    ),
)
async def generate_test_certificate(
    common_name: str = "Startup-PDF Evaluation Signer",
) -> dict[str, str]:
    cert_pem, key_pem = PdfSignatureEngine.generate_test_certificate(common_name=common_name)
    return {
        "certPem": cert_pem.decode("utf-8"),
        "keyPem": key_pem.decode("utf-8"),
        "commonName": common_name,
        "note": (
            "Ephemeral test certificate generated for evaluation. "
            "For legal signatures, use your organization's CA certificate."
        ),
    }
