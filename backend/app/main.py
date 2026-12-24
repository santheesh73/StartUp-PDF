from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import get_storage
from app.api.v1.api import api_router
from app.core.catalog import load_catalog
from app.core.config import settings
from app.core.logging import logger
from app.engines.pdf.document import ToolError


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Check the catalog, run startup retention cleanup and log a graceful shutdown."""
    load_catalog()  # Refuse to start without the real catalog
    try:
        purged = get_storage().purge_expired()
        logger.info("Startup retention cleanup complete (purged %d expired items).", purged)
    except Exception as err:
        logger.warning("Startup retention cleanup failed: %s", err)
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

# Cross-Origin Resource Sharing (CORS) Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ToolError)
async def tool_error_handler(request: Request, exc: ToolError) -> JSONResponse:
    """A document or a parameter that a tool cannot work with is the caller's to fix."""
    unavailable = exc.code.endswith("_UNAVAILABLE")
    return JSONResponse(
        status_code=503 if unavailable else 400,
        content={
            "code": exc.code,
            "error": exc.code,
            "message": str(exc),
            "details": exc.details or {},
            "correlationId": request.headers.get("x-correlation-id"),
            "retryable": False,
        },
    )


@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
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
            "details": {"errors": exc.errors()},
            "correlationId": correlation_id,
            "retryable": False,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Format unhandled server exceptions into contract-compliant ErrorResponse safely."""
    correlation_id = request.headers.get("x-correlation-id")
    logger.exception("Unhandled server exception: %s", exc)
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
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "message": "Startup-PDF Processing Backend",
        "version": settings.VERSION,
        "docs": f"{settings.API_V1_STR}/docs",
    }


logger.info("Startup-PDF backend initialized (Version: %s)", settings.VERSION)
