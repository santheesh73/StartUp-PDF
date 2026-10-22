from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.api import api_router
from app.core.config import settings
from app.core.logging import logger

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    description=(
        "Startup-PDF REST Processing Service. "
        "Provides contract-validated PDF job creation, tracking, and execution."
    ),
)

# Cross-Origin Resource Sharing (CORS) Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
