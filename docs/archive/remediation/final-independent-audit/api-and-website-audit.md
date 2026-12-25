# Independent Audit 6 — API Contracts & Website Integration

**Audit Date:** 2026-12-01

## 1. Verified Components
- `contracts/tool-catalog.json` and `mobile/lib/data/local/tool_catalog_data.dart` pass `validate_catalog.py` (33/33 tools, 8/8 categories).
- `website/` passes `tsc --noEmit`, `next lint`, `vitest run` (11 files, 106 tests), and `next build` (44/44 static pages).
- `website/next.config.mjs` sets `poweredByHeader: false` and baseline HTTP security headers.
- `website/lib/api/client.ts` `downloadFile()` targets `/files/{id}/download` and `downloadJobOutput()` targets `/jobs/{id}/download`.

## 2. Contract & Integration Gaps Found
1. **MEDIUM — OpenAPI Spec Drift (`contracts/openapi.yaml`):**
   - `contracts/openapi.yaml` does not yet document the Phase 14/15 routes: `/api/v1/auth/*`, `/api/v1/ai/*`, `/api/v1/files/{file_id}/download`, `/api/v1/health/live`, and `/api/v1/health/ready`.
2. **MEDIUM — Website Auth UI/Client Gap (`website/lib/api/client.ts`):**
   - `StartupPdfApiClient` has no `/auth/login`, `/auth/register`, or `Authorization: Bearer` header support yet. If `AUTH_REQUIRED=true` is enabled on the backend, the website UI cannot authenticate users until auth flows are wired.
