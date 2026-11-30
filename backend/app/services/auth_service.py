"""Authentication, Scrypt Password Hashing & Revocable Token Service."""

import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, status

from app.core.config import settings
from app.db.database import DatabaseManager, get_db_manager


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + pad).encode("ascii"))


def hash_password(password: str) -> str:
    """Hash password with scrypt and a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification of scrypt password hash."""
    try:
        scheme, salt_hex, hash_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


class AuthService:
    """Manages user registration, login, token signing, refresh, and logout revocation."""

    def __init__(self, db: DatabaseManager | None = None) -> None:
        self.db = db or get_db_manager()

    def _sign_token(self, payload: dict[str, object]) -> str:
        header_b64 = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
        payload_b64 = _b64url_encode(json.dumps(payload).encode("utf-8"))
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        sig = hmac.new(
            settings.AUTH_SECRET_KEY.encode("utf-8"),
            signing_input,
            hashlib.sha256,
        ).digest()
        return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"

    def verify_token(self, token: str, expected_type: str = "access") -> dict[str, object]:
        """Verify HMAC signature, expiration, token type, and session revocation."""
        try:
            parts = token.split(".")
            if len(parts) != 3:
                raise ValueError("Malformed token")
            header_b64, payload_b64, sig_b64 = parts
            signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
            expected_sig = hmac.new(
                settings.AUTH_SECRET_KEY.encode("utf-8"),
                signing_input,
                hashlib.sha256,
            ).digest()
            actual_sig = _b64url_decode(sig_b64)
            if not hmac.compare_digest(actual_sig, expected_sig):
                raise ValueError("Invalid signature")

            payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
            if payload.get("type") != expected_type:
                raise ValueError("Wrong token type")
            exp = int(payload.get("exp", 0))
            if datetime.now(UTC).timestamp() >= exp:
                raise ValueError("Token expired")

            jti = str(payload.get("jti", ""))
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT revoked FROM sessions WHERE jti = ?;",
                    (jti,),
                ).fetchone()
                if not row or int(row["revoked"]) != 0:
                    raise ValueError("Session revoked or unknown")
            return dict(payload)
        except ValueError as err:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "UNAUTHORIZED", "message": f"Authentication failed: {err}"},
                headers={"WWW-Authenticate": "Bearer"},
            ) from err
        except Exception as err:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "UNAUTHORIZED", "message": "Invalid authentication token."},
                headers={"WWW-Authenticate": "Bearer"},
            ) from err

    def register(self, email: str, password: str) -> dict[str, str]:
        normalized = email.strip().lower()
        if "@" not in normalized or len(password) < 8:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_CREDENTIALS_INPUT",
                    "message": "Valid email and password (min 8 chars) are required.",
                },
            )
        user_id = str(uuid4())
        pw_hash = hash_password(password)
        now = datetime.now(UTC).isoformat()

        with self.db.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                existing = conn.execute(
                    "SELECT user_id FROM users WHERE email = ?;",
                    (normalized,),
                ).fetchone()
                if existing:
                    conn.execute("ROLLBACK;")
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail={"code": "USER_EXISTS", "message": "Email already registered."},
                    )
                conn.execute(
                    "INSERT INTO users(user_id, email, password_hash, created_at) "
                    "VALUES (?, ?, ?, ?);",
                    (user_id, normalized, pw_hash, now),
                )
                conn.execute("COMMIT;")
            except HTTPException:
                raise
            except Exception:
                conn.execute("ROLLBACK;")
                raise
        return {"userId": user_id, "email": normalized}

    def login(self, email: str, password: str) -> dict[str, object]:
        normalized = email.strip().lower()
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT user_id, email, password_hash FROM users WHERE email = ?;",
                (normalized,),
            ).fetchone()
            if not row or not verify_password(password, row["password_hash"]):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"code": "INVALID_CREDENTIALS", "message": "Invalid email or password."},
                )
            user_id = str(row["user_id"])

        return self._issue_session_tokens(user_id=user_id, email=normalized)

    def _issue_session_tokens(self, user_id: str, email: str) -> dict[str, object]:
        jti = str(uuid4())
        now = datetime.now(UTC)
        access_exp = now + timedelta(minutes=settings.AUTH_TOKEN_TTL_MINUTES)
        refresh_exp = now + timedelta(minutes=settings.AUTH_REFRESH_TTL_MINUTES)

        access_token = self._sign_token(
            {
                "sub": user_id,
                "email": email,
                "jti": jti,
                "type": "access",
                "iat": int(now.timestamp()),
                "exp": int(access_exp.timestamp()),
            }
        )
        refresh_token = self._sign_token(
            {
                "sub": user_id,
                "email": email,
                "jti": jti,
                "type": "refresh",
                "iat": int(now.timestamp()),
                "exp": int(refresh_exp.timestamp()),
            }
        )
        refresh_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

        with self.db.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                conn.execute(
                    "INSERT INTO sessions(jti, user_id, refresh_token_hash, expires_at, revoked) "
                    "VALUES (?, ?, ?, ?, 0);",
                    (jti, user_id, refresh_hash, refresh_exp.isoformat()),
                )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise

        return {
            "accessToken": access_token,
            "refreshToken": refresh_token,
            "tokenType": "bearer",
            "expiresIn": settings.AUTH_TOKEN_TTL_MINUTES * 60,
            "userId": user_id,
            "email": email,
        }

    def refresh(self, refresh_token: str) -> dict[str, object]:
        payload = self.verify_token(refresh_token, expected_type="refresh")
        old_jti = str(payload["jti"])
        user_id = str(payload["sub"])
        email = str(payload["email"])
        refresh_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT refresh_token_hash, revoked FROM sessions WHERE jti = ?;",
                (old_jti,),
            ).fetchone()
            if (
                not row
                or int(row["revoked"]) != 0
                or not hmac.compare_digest(str(row["refresh_token_hash"]), refresh_hash)
            ):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"code": "INVALID_REFRESH_TOKEN", "message": "Refresh token invalid."},
                )
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute("UPDATE sessions SET revoked = 1 WHERE jti = ?;", (old_jti,))
            conn.execute("COMMIT;")

        return self._issue_session_tokens(user_id=user_id, email=email)

    def logout(self, jti: str) -> None:
        with self.db.connection() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute("UPDATE sessions SET revoked = 1 WHERE jti = ?;", (jti,))
            conn.execute("COMMIT;")
