# Independent Audit 4 — Authentication, Authorization & Security

**Audit Date:** 2026-12-01

## 1. Verified Controls
- `scrypt` password hashing (`n=16384, r=8, p=1, dklen=32`) with random 16-byte salt and `hmac.compare_digest`.
- HMAC-SHA256 bearer tokens with `exp`, `jti` session table, `/auth/refresh` rotation, and `/auth/logout` revocation.
- `upload.py`, `jobs.py`, and `ai.py` enforce `get_optional_user()`, `enforce_resource_ownership()`, and `RateLimiter` (`429` via SQLite `rate_limits`).
- HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store`), magic-byte upload checks, and path traversal sanitization.

## 2. Security Vulnerabilities Identified
1. **HIGH — Missing Ownership & Auth Checks on Direct Processing Routers:**
   - `backend/app/api/v1/endpoints/documents.py`, `signatures.py`, `comparison.py`, `security.py`, and `optimization.py` do **not** call `get_optional_user()`, `enforce_resource_ownership()`, `RateLimiter`, or `repo.record_file_owner()` on generated outputs. Any caller knowing a `fileId` can process another user's uploaded PDF through these endpoints even when `AUTH_REQUIRED=true`.
2. **MEDIUM — Unscoped `Idempotency-Key` Lookup (`job_repository.py`):**
   - `get_job_by_idempotency_key` does not filter by `owner_id`, allowing cross-user `JobResponse` metadata disclosure if two users use the same `Idempotency-Key`.
3. **MEDIUM — Per-Process Ephemeral `AUTH_SECRET_KEY` Default (`config.py`):**
   - Defaulting `AUTH_SECRET_KEY = secrets.token_urlsafe(32)` generates different signing keys per worker process unless explicitly set in `.env`.
4. **LOW — `AUTH_REQUIRED` Defaults to `False`:** Safe for anonymous single-user dev, must be set `true` in multi-tenant production (already set in `.env.example`).
