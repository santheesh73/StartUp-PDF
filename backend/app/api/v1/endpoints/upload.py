import io
import zipfile
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Header, HTTPException, Response, UploadFile, status

from app.api.deps import (
    enforce_resource_ownership,
    get_job_repository,
    get_optional_user,
    get_storage,
)
from app.core.config import settings
from app.core.logging import logger
from app.db.job_repository import JobRepository
from app.engines.conversion.office_input import OLE_MAGIC
from app.schemas.error import ErrorResponse
from app.schemas.upload import FileUploadResponse
from app.storage.interface import FileStorage
from app.storage.local_storage import is_valid_pdf_content, sanitize_filename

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
    repo: JobRepository = Depends(get_job_repository),
    current_user: dict[str, object] | None = Depends(get_optional_user),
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

    # 4. Format-aware validation and content type resolution
    lower_name = raw_filename.lower()
    content_type = "application/pdf"

    if lower_name.endswith(".pdf"):
        if not is_valid_pdf_content(content):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_PDF",
                    "message": (
                        "Uploaded file does not appear to be a valid PDF document. "
                        "File must begin with '%PDF-' header and conform to ISO 32000-1 "
                        "specifications."
                    ),
                    "details": {"filename": raw_filename},
                },
            )
        content_type = "application/pdf"

    elif lower_name.endswith((".docx", ".doc")):
        is_legacy = content.startswith(OLE_MAGIC)
        if not is_legacy and not zipfile.is_zipfile(io.BytesIO(content)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FORMAT",
                    "message": (
                        f"Uploaded file '{raw_filename}' is not a valid "
                        "Word document (.docx or .doc)."
                    ),
                    "details": {"filename": raw_filename},
                },
            )
        content_type = (
            "application/msword"
            if is_legacy
            else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

    elif lower_name.endswith((".pptx", ".ppt")):
        is_legacy = content.startswith(OLE_MAGIC)
        if not is_legacy and not zipfile.is_zipfile(io.BytesIO(content)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FORMAT",
                    "message": (
                        f"Uploaded file '{raw_filename}' is not a valid "
                        "PowerPoint presentation (.pptx or .ppt)."
                    ),
                    "details": {"filename": raw_filename},
                },
            )
        content_type = (
            "application/vnd.ms-powerpoint"
            if is_legacy
            else "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )

    elif lower_name.endswith((".xlsx", ".xls")):
        is_legacy = content.startswith(OLE_MAGIC)
        if not is_legacy and not zipfile.is_zipfile(io.BytesIO(content)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FORMAT",
                    "message": (
                        f"Uploaded file '{raw_filename}' is not a valid "
                        "Excel workbook (.xlsx or .xls)."
                    ),
                    "details": {"filename": raw_filename},
                },
            )
        content_type = (
            "application/vnd.ms-excel"
            if is_legacy
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    elif lower_name.endswith((".html", ".htm")):
        content_type = "text/html"

    elif lower_name.endswith((".jpg", ".jpeg")):
        if not (len(content) >= 3 and content[:3] == b"\xff\xd8\xff"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FORMAT",
                    "message": (
                        f"Uploaded file '{raw_filename}' does not contain "
                        "valid JPEG image data."
                    ),
                    "details": {"filename": raw_filename},
                },
            )
        content_type = "image/jpeg"

    elif lower_name.endswith(".png"):
        if not (len(content) >= 8 and content[:8] == b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FORMAT",
                    "message": (
                        f"Uploaded file '{raw_filename}' does not contain "
                        "valid PNG image data."
                    ),
                    "details": {"filename": raw_filename},
                },
            )
        content_type = "image/png"

    elif lower_name.endswith((".webp", ".bmp")):
        content_type = "image/webp" if lower_name.endswith(".webp") else "image/bmp"

    else:
        # Default fallback: check if it's a valid PDF
        if not is_valid_pdf_content(content):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_PDF",
                    "message": (
                        "Uploaded file does not appear to be a valid PDF document. "
                        "File must begin with '%PDF-' header and conform to ISO 32000-1 "
                        "specifications."
                    ),
                    "details": {"filename": raw_filename},
                },
            )
        content_type = "application/pdf"

    # 5. Generate server-side UUID storage token and record ownership
    file_id = uuid4()
    meta = storage.save_upload(
        file_id=file_id,
        filename=raw_filename,
        content=content,
        content_type=content_type,
        ttl_minutes=settings.FILE_RETENTION_MINUTES,
    )
    owner_id = str(current_user["sub"]) if current_user and "sub" in current_user else None
    repo.record_file_owner(file_id, owner_id, "upload")

    return FileUploadResponse(
        fileId=meta.file_id,
        filename=meta.filename,
        sizeBytes=meta.size_bytes,
        contentType=meta.content_type,
        expiresAt=meta.expires_at,
        uploadedAt=meta.created_at,
    )


@router.get(
    "/files/{file_id}/download",
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Processed output binary stream",
        },
        403: {"model": ErrorResponse, "description": "Forbidden artifact category"},
        404: {"model": ErrorResponse, "description": "Artifact not found or expired"},
    },
    summary="Download processed output file",
    description="Stream a processed output artifact by outputFileId.",
)
async def download_output_file(
    file_id: UUID,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> Response:
    """Serve a stored output artifact securely with strict attachment headers."""
    enforce_resource_ownership(repo.get_file_owner(file_id), current_user)
    meta = storage.get_metadata(file_id)
    if not meta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "RESULT_EXPIRED",
                "message": (
                    "The requested output artifact was not found or has expired under retention."
                ),
            },
        )

    if meta.category != "output":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN_DOWNLOAD",
                "message": "Direct download is restricted to processed output artifacts.",
            },
        )

    try:
        content = storage.read_bytes(file_id)
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "RESULT_NOT_FOUND",
                "message": "Output file was not found in storage repository.",
            },
        ) from None

    safe_name = sanitize_filename(meta.filename)
    headers = {
        "Content-Disposition": f'attachment; filename="{safe_name}"',
        "Content-Type": meta.content_type or "application/pdf",
        "Content-Length": str(len(content)),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    }
    return Response(
        content=content,
        media_type=meta.content_type or "application/pdf",
        headers=headers,
    )
