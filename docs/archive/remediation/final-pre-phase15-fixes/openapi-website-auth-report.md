# AUD-04 — OpenAPI Contract & Website Authentication Report

**Date:** 2026-12-04

## Changes Implemented
- Synchronized `contracts/openapi.yaml` with `BearerAuth` `securitySchemes`, `AuthCredentialsRequest`, `AuthLoginResponse`, and all missing endpoints:
  - `/api/v1/health/live`, `/api/v1/health/ready`
  - `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/refresh`, `/api/v1/auth/logout`, `/api/v1/auth/me`
  - `/api/v1/files/{fileId}/download`
  - `/api/v1/ai/summarize`, `/api/v1/ai/translate`
- Updated `website/lib/api/types.ts` and `website/lib/api/client.ts` with:
  - In-memory `setAuthToken()` / `getAuthToken()` (never logged).
  - Automatic `Authorization: Bearer <token>` injection on `request()`, `uploadFile()`, and `downloadFile()` / `downloadJobOutput()` when a token is present.
  - `register()`, `login()`, `refreshSession()`, `logout()`, `getMe()` methods.
  - Clean unauthenticated operation when `authToken` is `null`.

## Verification
- `python contracts/validate_catalog.py` & `python scripts/validate_catalog.py`: **PASSED (33/33)**
- `website/tests/auth-client.test.ts`: **3/3 passed** (unauthenticated mode, login/Bearer/logout, 401/403 non-retryable `ApiError`).
