# Startup-PDF — Website Testing Strategy & Verification Suite
## Phase 7 Frontend Automated Testing Documentation

**Document ID:** DOC-TEST-007  
**Project:** Startup-PDF  
**Subsystem:** Next.js Web Application (`website/`)  
**Date:** 2026-10-22  
**Framework:** Vitest 2.1.9, TypeScript 5.6.3, Next.js 14.2.15  

---

## 1. Overview

The Startup-PDF website testing suite verifies contract conformance, client-side input validation, API communication, asynchronous job lifecycle transitions, output binary verification, and accessibility invariants.

All tests run without requiring a live network backend, using deterministic mock fixtures and real typed schemas.

---

## 2. Test Suite Breakdown

### 2.1 `tests/api-client.test.ts` (13 tests)
Validates `StartupPdfApiClient`:
- **Health Check:** `getHealth()` requests `/health` and parses operational status.
- **Job Creation:** `createJob()` propagates idempotency keys and correlation IDs.
- **Error Normalization:** Converts HTTP 400, 404, 409, 413, and 500 responses into typed `ApiError` instances.
- **Multipart Upload:** `uploadFile()` sends `multipart/form-data` and returns `FileUploadResponse`.
- **Status Polling:**
  - `pollJobStatus()` executes polling loops with exponential backoff.
  - Aborts immediately on caller `AbortSignal`.
  - Terminates upon reaching `succeeded`, `failed`, `cancelled`, or `expired`.
  - Enforces `maxAttempts` timeout protection (`POLLING_TIMEOUT`).
- **Cooperative Cancellation:** `cancelJob()` calls `POST /jobs/{id}/cancel`.
- **Output Download & Verification:**
  - `downloadJobOutput()` retrieves binary stream.
  - Verifies ISO 32000-1 `%PDF-` signature magic bytes.
  - Rejects corrupted or non-PDF binary payloads (`CORRUPTED_OUTPUT_SIGNATURE`).
  - Cleans up temporary object URLs within 1000ms.

### 2.2 `tests/validation.test.ts` (23 tests)
Validates client-side validation utilities in `lib/validation.ts`:
- **File Validation (`validatePdfFile`):**
  - Accepts valid PDF files up to 50MB (`MAX_UPLOAD_SIZE_BYTES`).
  - Rejects empty 0-byte files.
  - Rejects files exceeding 50MB.
  - Rejects non-`.pdf` extensions (e.g., `.exe`, `.docx`, `.png`).
  - Rejects invalid MIME types when present.
- **PDF Signature Verification (`isPdfSignatureValid`):**
  - Identifies `%PDF-` ASCII magic bytes within the first 1024 bytes.
  - Rejects corrupt or truncated headers.
- **Filename Sanitization (`sanitizeFilename`):**
  - Strips path traversal sequences (`../`, `..\`).
  - Strips control characters (ASCII 0–31 and 127).
  - Replaces illegal file characters (`<>:"/\\|?*`) with underscores.
  - Enforces `.pdf` extension.
- **Rotation Parameters (`validateRotationParameters`):**
  - Enforces angles: 90°, 180°, 270°.
  - Rejects illegal angles (e.g., 45°, 360°, 0°).
- **Page Range Parser (`parsePageRanges`):**
  - Parses "all", "1, 3-5, 8".
  - Rejects syntax errors, negative numbers, and out-of-bounds indices.

### 2.3 `tests/catalog.test.ts` (10 tests)
Validates `lib/catalog.ts`:
- Loads exactly 33 canonical tools from `contracts/tool-catalog.json`.
- Enforces unique stable IDs.
- Verifies capability classification:
  - `rotate-pdf` is `online_verified`.
  - 13 tools are `mobile_offline`.
  - 20 tools are `planned`.
- Verifies category groupings and keyword search filters.

### 2.4 `tests/workspace-lifecycle.test.ts` (5 tests)
Validates the complete online processing lifecycle:
- Simulates file intake, upload, and job creation.
- Simulates polling through `queued` → `processing` → `succeeded`.
- Simulates job failure handling with structured error banners.
- Simulates user-initiated cooperative cancellation.
- Simulates verified binary download and post-completion reset.

### 2.5 `tests/contracts.test.ts` (11 tests)
Validates API contracts:
- Verifies `contracts/openapi.yaml` matches frontend schema types.
- Validates job request, response, and error schemas.

### 2.6 `tests/workspace.test.ts` (4 tests)
Validates baseline workspace form state and schema generation.

---

## 3. Test Execution Results

```bash
cd website
npm test
```

**Results:**
- Test Files: 6 passed (6)
- Tests: 66 passed (66)
- Exit Code: 0

---

## 4. Static Analysis & Build Verification

| Check | Command | Exit Code | Outcome |
|---|---|---|---|
| **TypeScript Typecheck** | `npm run typecheck` (`tsc --noEmit`) | 0 | 0 errors across all routes and components |
| **ESLint Analysis** | `npm run lint` (`next lint`) | 0 | No warnings or errors |
| **Production Build** | `npm run build` (`next build`) | 0 | 44 static/SSG pages generated (including 33 tool routes) |

---

## 5. Continuous Integration (CI) Alignment

The Phase 7 website checks align directly with `.github/workflows/website.yml`:
1. `npm ci`
2. `npm run typecheck`
3. `npm run lint`
4. `npm test`
5. `npm run build`

All 5 steps pass cleanly and locally.
