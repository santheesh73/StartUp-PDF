"""Authentication endpoints: register, login, refresh, logout, profile."""

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field

from app.api.deps import get_auth_service, get_rate_limiter, get_required_user
from app.core.config import settings
from app.core.rate_limiter import RateLimiter, client_rate_key
from app.schemas.error import ErrorResponse
from app.services.auth_service import AuthService

router = APIRouter()


class AuthCredentialsRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)


class RefreshTokenRequest(BaseModel):
    refreshToken: str = Field(..., min_length=10)


@router.post(
    "/auth/register",
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
    summary="Register user account",
)
async def register_user(
    payload: AuthCredentialsRequest,
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> dict[str, str]:
    limiter.check(client_rate_key(request, "auth"), settings.RATE_LIMIT_AUTH_PER_MIN)
    return auth.register(email=payload.email, password=payload.password)


@router.post(
    "/auth/login",
    responses={401: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    summary="Authenticate user and issue access/refresh tokens",
)
async def login_user(
    payload: AuthCredentialsRequest,
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> dict[str, object]:
    limiter.check(client_rate_key(request, "auth"), settings.RATE_LIMIT_AUTH_PER_MIN)
    return auth.login(email=payload.email, password=payload.password)


@router.post(
    "/auth/refresh",
    responses={401: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    summary="Rotate refresh token and issue new access token",
)
async def refresh_session(
    payload: RefreshTokenRequest,
    request: Request,
    auth: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> dict[str, object]:
    limiter.check(client_rate_key(request, "auth"), settings.RATE_LIMIT_AUTH_PER_MIN)
    return auth.refresh(payload.refreshToken)


@router.post("/auth/logout", summary="Revoke current session token")
async def logout_user(
    user: dict[str, object] = Depends(get_required_user),
    auth: AuthService = Depends(get_auth_service),
) -> dict[str, str]:
    auth.logout(str(user["jti"]))
    return {"status": "logged_out"}


@router.get("/auth/me", summary="Return authenticated user profile")
async def get_me(
    user: dict[str, object] = Depends(get_required_user),
) -> dict[str, object]:
    return {"userId": user["sub"], "email": user["email"]}
