import zipfile
from pathlib import Path
from typing import BinaryIO
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from starlette.datastructures import UploadFile
from starlette.types import Message

from app.api.deps import (
    download_response,
    enforce_resource_ownership,
    get_job_repository,
    get_optional_user,
    get_rate_limiter,
    get_storage,
    quota_key,
)
from app.core.config import settings
from app.core.rate_limiter import RateLimiter, client_rate_key
from app.db.job_repository import JobRepository
from app.engines.office.package import OLE_MAGIC
from app.schemas.error import ErrorResponse
from app.schemas.upload import FileUploadResponse
from app.storage.interface import FileStorage
from app.storage.local_storage import is_valid_pdf_content

router = APIRouter()

# The body is read by hand, so that a large file is refused while it is still being sent
UPLOAD_BODY = {
    "requestBody": {
        "required": True,
        "content": {"multipart/form-data": {"schema": {
            "type": "object", "required": ["file"],
            "properties": {"file": {"type": "string", "format": "binary"}},
        }}},
    }
}
MULTIPART_OVERHEAD = 64 * 1024
OFFICE = "application/vnd.openxmlformats-officedocument."
TYPES = {
    ".pdf": "application/pdf",
    ".docx": f"{OFFICE}wordprocessingml.document",
    ".pptx": f"{OFFICE}presentationml.presentation",
    ".xlsx": f"{OFFICE}spreadsheetml.sheet",
    ".doc": "application/msword",
    ".ppt": "application/vnd.ms-powerpoint",
    ".xls": "application/vnd.ms-excel",
    ".html": "text/html", ".htm": "text/html",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".bmp": "image/bmp",
}


def _error(code: int, name: str, message: str, **details: object) -> HTTPException:
    return HTTPException(code, {"code": name, "message": message, "details": details})


def _too_large() -> HTTPException:
    limit = settings.MAX_UPLOAD_SIZE_BYTES
    return _error(
        status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "FILE_TOO_LARGE",
        f"Uploaded file exceeds maximum permitted limit of {limit} bytes.", maxAllowedBytes=limit,
    )


async def _receive_file(request: Request) -> UploadFile:
    """Read the form to a temporary file on disk. Stop as soon as the limit is passed."""
    limit = settings.MAX_UPLOAD_SIZE_BYTES + MULTIPART_OVERHEAD
    announced = request.headers.get("content-length", "")
    if announced.isdigit() and int(announced) > limit:
        raise _too_large()
    received = 0

    async def receive() -> Message:
        nonlocal received
        message = await request.receive()
        received += len(message.get("body", b""))
        if received > limit:
            raise _too_large()
        return message

    form = await Request(request.scope, receive).form(max_files=1, max_fields=5)
    file = form.get("file")
    if not isinstance(file, UploadFile):
        raise RequestValidationError(
            [{"type": "missing", "loc": ("body", "file"), "msg": "Field required", "input": None}]
        )
    return file


def _content_type(file: BinaryIO, name: str) -> str:
    """The type that belongs to the name. Raises an error if the content is something else."""
    extension = Path(name.lower()).suffix
    kind = TYPES.get(extension, "application/pdf")
    start = file.read(1024)
    if kind == "application/pdf":
        if not is_valid_pdf_content(start):
            raise _error(
                status.HTTP_400_BAD_REQUEST, "INVALID_PDF",
                "Uploaded file does not appear to be a valid PDF document.",
            )
        return kind
    signatures = {
        "image/jpeg": start.startswith(b"\xff\xd8\xff"),
        "image/png": start.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": start[:4] == b"RIFF" and start[8:12] == b"WEBP",
        "image/bmp": start.startswith(b"BM"),
        "text/html": b"\x00" not in start,
        **{TYPES[old]: start.startswith(OLE_MAGIC) for old in (".doc", ".ppt", ".xls")},
    }
    if not (signatures[kind] if kind in signatures else zipfile.is_zipfile(file)):
        raise _error(
            status.HTTP_400_BAD_REQUEST, "INVALID_FORMAT",
            f"The content of the uploaded file is not that of a {extension} file.",
        )
    return kind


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
    openapi_extra=UPLOAD_BODY,
)
@router.post(
    "/upload",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def upload_file(
    request: Request,
    storage: FileStorage = Depends(get_storage),
    repo: JobRepository = Depends(get_job_repository),
    limiter: RateLimiter = Depends(get_rate_limiter),
    current_user: dict[str, object] | None = Depends(get_optional_user),
) -> FileUploadResponse:
    """Accept and validate an uploaded document into private temporary storage."""
    owner_id = str(current_user["sub"]) if current_user and "sub" in current_user else None
    limiter.check(
        client_rate_key(request, "upload", owner_id), settings.RATE_LIMIT_UPLOADS_PER_MIN
    )
    quota = quota_key(request, owner_id)
    used = repo.storage_used(quota)
    file = await _receive_file(request)
    try:
        size = file.size or 0
        if size == 0:
            raise _error(
                status.HTTP_400_BAD_REQUEST, "EMPTY_FILE",
                "Uploaded file is empty (0 bytes). A valid PDF file is required.",
            )
        if size > settings.MAX_UPLOAD_SIZE_BYTES:
            raise _too_large()
        if used + size > settings.MAX_STORAGE_PER_USER_BYTES:
            raise _error(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "STORAGE_LIMIT_REACHED",
                "Your files use all of your storage. They are deleted "
                f"{settings.FILE_RETENTION_MINUTES} minutes after they were stored.",
                maxStorageBytes=settings.MAX_STORAGE_PER_USER_BYTES,
            )
        name = file.filename or "document.pdf"
        kind = _content_type(file.file, name)
        await file.seek(0)
        meta = await run_in_threadpool(storage.save_upload, uuid4(), name, file.file, kind)
    finally:
        await file.close()
    repo.record_file_owner(
        meta.file_id, owner_id, "upload", size_bytes=meta.size_bytes, quota_key=quota,
        expires_at=meta.expires_at,
    )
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
    if not meta or not meta.storage_path.is_file():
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

    return download_response(meta)
