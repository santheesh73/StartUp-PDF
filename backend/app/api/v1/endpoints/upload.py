from uuid import uuid4

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile, status

from app.api.deps import get_storage
from app.core.config import settings
from app.core.logging import logger
from app.schemas.error import ErrorResponse
from app.schemas.upload import FileUploadResponse
from app.storage.interface import FileStorage
from app.storage.local_storage import is_valid_pdf_content

router = APIRouter()


@router.post(
    "/files/upload",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid file, empty upload, or malformed PDF",
        },
        413: {"model": ErrorResponse, "description": "Uploaded file exceeds size limit"},
        422: {"model": ErrorResponse, "description": "Schema or multipart validation failure"},
    },
    summary="Upload PDF file",
    description="Intake user document for online processing into isolated private storage.",
)
@router.post(
    "/upload",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def upload_file(
    file: UploadFile = File(..., description="PDF document binary stream"),
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
    storage: FileStorage = Depends(get_storage),
) -> FileUploadResponse:
    """Accept and validate an uploaded PDF document into private temporary storage."""
    raw_filename = file.filename or "document.pdf"

    # 1. Read uploaded binary stream
    content = await file.read()
    size_bytes = len(content)

    logger.info(
        "File upload intake: '%s' (%d bytes, correlation: %s)",
        raw_filename,
        size_bytes,
        x_correlation_id,
    )

    # 2. Reject empty uploads
    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "EMPTY_FILE",
                "message": "Uploaded file is empty (0 bytes). A valid PDF file is required.",
                "details": {"filename": raw_filename},
            },
        )

    # 3. Enforce maximum upload size limit
    if size_bytes > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={
                "code": "FILE_TOO_LARGE",
                "message": (
                    f"Uploaded file ({size_bytes} bytes) exceeds maximum permitted limit "
                    f"of {settings.MAX_UPLOAD_SIZE_BYTES} bytes."
                ),
                "details": {
                    "filename": raw_filename,
                    "sizeBytes": size_bytes,
                    "maxAllowedBytes": settings.MAX_UPLOAD_SIZE_BYTES,
                },
            },
        )

    # 4. Validate ISO 32000-1 PDF content structure
    if not is_valid_pdf_content(content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_PDF",
                "message": (
                    "Uploaded file does not appear to be a valid PDF document. "
                    "File must begin with '%PDF-' header and conform to ISO 32000-1 specifications."
                ),
                "details": {"filename": raw_filename},
            },
        )

    # 5. Generate server-side UUID storage token
    file_id = uuid4()
    meta = storage.save_upload(
        file_id=file_id,
        filename=raw_filename,
        content=content,
        content_type="application/pdf",
        ttl_minutes=settings.FILE_RETENTION_MINUTES,
    )

    return FileUploadResponse(
        fileId=meta.file_id,
        filename=meta.filename,
        sizeBytes=meta.size_bytes,
        contentType=meta.content_type,
        expiresAt=meta.expires_at,
        uploadedAt=meta.created_at,
    )
