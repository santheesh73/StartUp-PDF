"""Authentication endpoints: register, login, refresh, logout, profile."""

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    Header,
    HTTPException,
    Request,
    Response,
    status,
)
from pydantic import BaseModel, Field

from app.api.deps import get_auth_service, get_optional_user, get_rate_limiter, get_required_user
from app.core.config import settings
from app.core.rate_limiter import RateLimiter, client_rate_key
from app.schemas.error import ErrorResponse
from app.services.auth_service import AuthService

router = APIRouter()


class AuthCredentialsRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)


class SessionResponse(BaseModel):
    accessToken: str
    tokenType: str = "bearer"
    expiresIn: int = Field(..., description="Seconds until the access token expires")
    userId: str
    email: str


COOKIE = "refresh_token"
COOKIE_PATH = f"{settings.API_V1_STR}/auth"


def _start_session(response: Response, session: dict[str, object]) -> SessionResponse:
    """Scripts never see the refresh token. The browser keeps it in a protected cookie."""
    response.set_cookie(
        COOKIE, str(session["refreshToken"]), max_age=settings.AUTH_REFRESH_TTL_MINUTES * 60,
        path=COOKIE_PATH, httponly=True, secure=True, samesite="strict",
    )
    return SessionResponse.model_validate(session)


def _require_known_origin(request: Request) -> None:
    """Other websites must not be able to use the cookie."""
    if request.headers.get("origin") not in settings.CORS_ORIGINS:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            {"code": "ORIGIN_NOT_ALLOWED", "message": "This website may not use the session."},
        )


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
def register_user(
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
def login_user(
    payload: AuthCredentialsRequest,
    request: Request,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> SessionResponse:
    limiter.check(client_rate_key(request, "auth"), settings.RATE_LIMIT_AUTH_PER_MIN)
    return _start_session(response, auth.login(email=payload.email, password=payload.password))


@router.post(
    "/auth/refresh",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
    summary="Rotate refresh token and issue new access token",
)
def refresh_session(
    request: Request,
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=COOKIE),
    auth: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> SessionResponse:
    limiter.check(client_rate_key(request, "refresh"), settings.RATE_LIMIT_JOBS_PER_MIN)
    _require_known_origin(request)
    if not refresh_token:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, {"code": "UNAUTHORIZED", "message": "Not signed in."}
        )
    return _start_session(response, auth.refresh(refresh_token))


@router.post("/auth/logout", summary="Revoke current session token")
def logout_user(
    request: Request,
    response: Response,
    authorization: str | None = Header(default=None),
    refresh_token: str | None = Cookie(default=None, alias=COOKIE),
    auth: AuthService = Depends(get_auth_service),
) -> dict[str, str]:
    """End the session. This also works with only the cookie, after the access token expired."""
    if authorization:
        user = get_required_user(get_optional_user(authorization, auth))
        auth.logout(str(user["jti"]))
    elif refresh_token:
        _require_known_origin(request)
        auth.logout(str(auth.verify_token(refresh_token, expected_type="refresh")["jti"]))
    response.delete_cookie(COOKIE, path=COOKIE_PATH, httponly=True, secure=True, samesite="strict")
    return {"status": "logged_out"}


@router.get("/auth/me", summary="Return authenticated user profile")
async def get_me(
    user: dict[str, object] = Depends(get_required_user),
) -> dict[str, object]:
    return {"userId": user["sub"], "email": user["email"]}
