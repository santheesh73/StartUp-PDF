# Startup-PDF — Authentication, Authorization & Multi-Tenancy Report

**Date:** 2026-11-30  
**Files:** `backend/app/services/auth_service.py`, `backend/app/api/v1/endpoints/auth.py`, `backend/app/api/deps.py`, `backend/app/core/rate_limiter.py`

## 1. Implemented Security Controls
- **Password Hashing:** `hashlib.scrypt` (`n=16384, r=8, p=1, dklen=32`) with random 16-byte salt and constant-time `hmac.compare_digest`.
- **Session Tokens:** HMAC-SHA256 signed access & refresh tokens with `jti` session tracking in SQLite `sessions` table, `/auth/refresh` rotation, and `/auth/logout` immediate revocation.
- **Multi-Tenant Ownership Isolation:** Every uploaded file, submitted job, and output artifact records `owner_id`. `enforce_resource_ownership()` blocks cross-user and anonymous access with `403 FORBIDDEN`.
- **Multi-Worker Rate Limiting:** `RateLimiter` persists sliding-window counters in SQLite `rate_limits` (`429 RATE_LIMIT_EXCEEDED` + `Retry-After` header).

## 2. Verification
Verified in `test_auth_lifecycle_and_multi_tenant_isolation` and `test_rate_limiter_enforces_limit_across_instances`:
- Cross-user `GET /jobs/{id}`, `GET /jobs/{id}/download`, `POST /jobs/{id}/cancel` all return `403`.
- Revoked tokens after `/auth/logout` return `401` on `/auth/me`.
- Rate limiter enforces thresholds across separate `RateLimiter` instances sharing the SQLite DB.
