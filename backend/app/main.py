from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.v1.api import api_router
from app.core.catalog import load_catalog
from app.core.config import settings
from app.core.logging import logger
from app.engines.pdf.document import ToolError
from app.schemas.error import ErrorResponse


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Refuse to start without the catalog. Clean-up is the task of the worker."""
    load_catalog()
    yield
    logger.info("Startup-PDF backend shutting down cleanly.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=None if settings.ENVIRONMENT == "production" else f"{settings.API_V1_STR}/docs",
    redoc_url=None if settings.ENVIRONMENT == "production" else f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan,
    description=(
        "Startup-PDF REST Processing Service. "
        "Provides contract-validated PDF job creation, tracking, and execution."
    ),
)


@app.middleware("http")
async def security_headers_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Attach baseline HTTP security headers to every backend response."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
    )
    if request.url.path.startswith(settings.API_V1_STR):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


class RequestSizeLimit:
    """Refuse a large request before it fills the memory. Uploads have a limit of their own."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"].endswith("/upload"):
            await self.app(scope, receive, send)
            return
        received = 0
        answered = False

        async def limited() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > settings.MAX_REQUEST_BYTES:
                raise HTTPException(413)
            return message

        async def answer(message: Message) -> None:
            """FastAPI calls every failure to read a request a syntax error. Say what it was."""
            nonlocal answered
            if received <= settings.MAX_REQUEST_BYTES:
                await send(message)
            elif not answered:
                answered = True
                await JSONResponse(status_code=413, content={
                    "code": "REQUEST_TOO_LARGE", "error": "REQUEST_TOO_LARGE",
                    "message": "The request is too large.",
                    "details": {"maxAllowedBytes": settings.MAX_REQUEST_BYTES},
                    "correlationId": None, "retryable": False,
                })(scope, receive, send)

        await self.app(scope, limited, answer)


app.add_middleware(RequestSizeLimit)

# Cross-Origin Resource Sharing (CORS) Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


ERROR_STATUS = {
    "SERVER_BUSY": 503,
    "PROCESSING_TIMEOUT": 422,
    "OUT_OF_MEMORY": 422,
    "PROCESSING_CRASHED": 422,
    "AI_PROVIDER_BUSY": 503,
    "AI_PROVIDER_ERROR": 502,
    "AI_PROVIDER_TIMEOUT": 504,
}


@app.exception_handler(ToolError)
async def tool_error_handler(request: Request, exc: ToolError) -> JSONResponse:
    """A document or a parameter that a tool cannot work with is the caller's to fix."""
    status = ERROR_STATUS.get(exc.code, 503 if exc.code.endswith("_UNAVAILABLE") else 400)
    return JSONResponse(
        status_code=status,
        content={
            "code": exc.code,
            "error": exc.code,
            "message": str(exc),
            "details": exc.details or {},
            "correlationId": request.headers.get("x-correlation-id"),
            "retryable": exc.retryable,
        },
    )


@app.exception_handler(StarletteHTTPException)
async def custom_http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Format all HTTP exceptions into contract-compliant ErrorResponse format."""
    correlation_id = request.headers.get("x-correlation-id")
    code = f"HTTP_{exc.status_code}"
    message = str(exc.detail)
    details: dict[str, object] = {"status_code": exc.status_code}

    if isinstance(exc.detail, dict):
        code = str(exc.detail.get("code", code))
        message = str(exc.detail.get("message", message))
        extra_details = exc.detail.get("details")
        if isinstance(extra_details, dict):
            details.update(extra_details)
    elif exc.status_code == 404:
        code = "RESOURCE_NOT_FOUND"
    elif exc.status_code == 409:
        code = "CONFLICT"
    elif exc.status_code == 400:
        code = "BAD_REQUEST"

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": code,
            "error": code,
            "message": message,
            "details": details,
            "correlationId": correlation_id,
            "retryable": exc.status_code >= 500 and exc.status_code != 501,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Format schema validation errors into contract-compliant ErrorResponse format."""
    correlation_id = request.headers.get("x-correlation-id")
    return JSONResponse(
        status_code=422,
        content={
            "code": "VALIDATION_ERROR",
            "error": "VALIDATION_ERROR",
            "message": "The submitted payload failed schema validation.",
            "details": {
                "errors": [  # Without the input, which can be a password
                    {"type": e["type"], "loc": list(e["loc"]), "msg": e["msg"]}
                    for e in exc.errors()
                ]
            },
            "correlationId": correlation_id,
            "retryable": False,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Format unhandled server exceptions into contract-compliant ErrorResponse safely."""
    correlation_id = request.headers.get("x-correlation-id")
    # The message or the traceback could contain private data
    logger.error("Unhandled server exception: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={
            "code": "INTERNAL_SERVER_ERROR",
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred during processing.",
            "details": {},
            "correlationId": correlation_id,
            "retryable": True,
        },
    )


# Attach Versioned API Router
app.include_router(
    api_router, prefix=settings.API_V1_STR, responses={422: {"model": ErrorResponse}}
)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {
        "message": "Startup-PDF Processing Backend",
        "version": settings.VERSION,
        "docs": f"{settings.API_V1_STR}/docs",
    }


logger.info("Startup-PDF backend initialized (Version: %s)", settings.VERSION)
