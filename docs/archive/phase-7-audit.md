# Startup-PDF — Phase 7 Initial Repository Audit
## Full Online Website Workspace & End-to-End PDF Processing Experience

**Audit Date:** 2026-10-22  
**Auditor:** Senior Frontend Architect & Principal Systems Engineer  
**Workspace:** `d:\Projects\Startup-PDF`  
**Git Branch:** `main` (clean at commit `6c4183f`)

---

## 1. Executive Summary

This audit establishes the baseline capabilities, interface contracts, backend readiness, and technical constraints required for implementing Phase 7: the official online PDF workspace.

Phases 1 through 6 established:
- **Phase 1:** Core system architecture, technology stack selections, and initial repository layout.
- **Phase 2:** Canonical 33-tool catalog (`contracts/tool-catalog.json`), OpenAPI 3.1.0 specifications (`contracts/openapi.yaml`), and strict shared schemas.
- **Phase 3:** Mobile engine foundation in Flutter/Dart using native bindings and permissive PDF parser.
- **Phase 4:** Mobile offline implementation for 5 core organizing tools (`merge-pdf`, `split-pdf`, `remove-pages`, `extract-pages`, `organize-pages`).
- **Phase 5:** Mobile offline implementation for 8 editing, conversion, and compression tools (`rotate-pdf`, `page-numbers`, `watermark`, `crop-pdf`, `jpg-to-pdf`, `pdf-to-jpg`, `compress-pdf`, `scan-to-pdf`).
- **Phase 6:** Secure online PDF processing backend in FastAPI/Python, with asynchronous job coordination, deterministic 6-state lifecycle (`queued` → `processing` → `succeeded` / `failed` / `cancelled` → `expired`), bounded local storage, retention policies, and an ISO 32000-1 pure-Python processing engine (`StandardPdfEngine`) with deep output validation for `rotate-pdf`.

---

## 2. Existing Website Capabilities

Inspection of `website/`:
- **Framework & Dependencies:** Next.js 14.2.15 (App Router), React 18.3.1, TypeScript 5.6.3, Tailwind CSS 3.4.14, Lucide React 0.453.0, Zod 3.23.8, Vitest 2.1.3.
- **Existing Routes:**
  - `/` (Landing page with marketing and architectural pillars).
  - `/workspace` (Preliminary Phase 1 form validating payload schemas without real network dispatch or real lifecycle tracking).
  - `/features` (Static list of the 33 planned tools).
  - `/download`, `/faq`, `/privacy`, `/contact` (Support and policy pages).
- **Existing Components (`components/ui/`):**
  - `Button`, `Card`, `DropZone`, `ToolCard`, `CategoryNav`, `StatusIndicator`, `Progress`, `ErrorMessage`, `ConfirmationDialog`, `EmptyState`, `Input`, `Label`.
  - Most UI components are well-typed, adhere to Tailwind tokens, and are ready for integration.
- **Existing API Layer (`lib/api/`):**
  - `StartupPdfApiClient` in `website/lib/api/client.ts` implements `getHealth`, `listTools`, `createJob`, `getJob`, `getJobResult`, `cancelJob`, `uploadFile`, and `getDownloadUrl`.
  - Base URL defaults to `/api/v1` or `NEXT_PUBLIC_API_URL`.
- **Existing Tests (`tests/`):**
  - `tests/api-client.test.ts` (7 tests verifying API client methods).
  - `tests/contracts.test.ts` (11 tests verifying schemas and catalog consistency).
  - `tests/workspace.test.ts` (4 tests validating job schema payloads).
  - Total: 22 passing Vitest tests.

---

## 3. Available Backend Endpoints & Contract Conformance

Inspecting `backend/app/api/v1/api.py` and `contracts/openapi.yaml`:
- **`GET /api/v1/health`**: Operational health and engine status.
- **`GET /api/v1/tools`**: Canonical tool discovery list.
- **`POST /api/v1/files/upload`**: Multipart file upload intake. Enforces:
  - Max file size: 50MB (`MAX_UPLOAD_SIZE_BYTES`).
  - MIME and magic byte validation (`%PDF-` header and `%%EOF` marker).
  - Path traversal sanitization.
  - Returns `FileUploadResponse` (`fileId`, `filename`, `sizeBytes`, `contentType`, `expiresAt`, `uploadedAt`).
- **`POST /api/v1/jobs`**: Job creation with idempotency and correlation ID headers. Returns HTTP 202 with `JobResponse`.
- **`GET /api/v1/jobs/{job_id}`**: Status check (`status`, `progressPercent`, `createdAt`, `completedAt`, `result`, `error`).
- **`POST /api/v1/jobs/{job_id}/cancel`**: Cooperative job cancellation.
- **`GET /api/v1/jobs/{job_id}/result`**: Succeeded job output metadata. Returns HTTP 409 if job is incomplete.
- **`GET /api/v1/jobs/{job_id}/download`**: Direct binary stream download with `Content-Disposition: attachment`, `Content-Length`, and `X-Content-Type-Options: nosniff`.

---

## 4. Actual Supported Online Tools

A critical rule of Phase 7 is: **Do not mark all 33 tools as online merely because they exist in the catalog.**

Inspection of `backend/app/engines/adapters/standard_engine.py`:
- Active Engine: `StandardPdfEngine` (ISO 32000-1 Permissive Pure Python).
- `SUPPORTED_TOOLS = {"rotate-pdf"}`.
- All other tools: When submitted to `/api/v1/jobs`, the backend accepts the job into `QUEUED` state but sets `error.code = "ENGINE_UNDER_EVALUATION"` with message explaining that the tool is valid but the backend processing engine is under evaluation.
- Therefore, **`rotate-pdf` is the sole fully-implemented and verified online backend operation**.
- Mobile status: In Phases 4 & 5, 13 tools were implemented for 100% offline mobile processing in Flutter.
- The website discovery and workspace must clearly distinguish:
  1. **Online Verified:** `rotate-pdf` (Full online execution, live polling, and verified output download).
  2. **Mobile Offline Available:** `merge-pdf`, `split-pdf`, `remove-pages`, `extract-pages`, `organize-pages`, `compress-pdf`, `jpg-to-pdf`, `pdf-to-jpg`, `page-numbers`, `watermark`, `crop-pdf`, `scan-to-pdf` (Available in the mobile app; online server engine under evaluation).
  3. **Planned:** Remaining 20 tools.

---

## 5. Upload & Result Retrieval Flow

The verified online execution flow is:
1. **Intake:** User selects a PDF document via file picker or drag-and-drop.
2. **Client Validation:** File size (<= 50MB), extension (`.pdf`), and MIME type (`application/pdf`).
3. **Upload Request:** File is uploaded via `POST /api/v1/files/upload`, receiving an immutable `fileId` (UUID).
4. **Job Submission:** `POST /api/v1/jobs` with payload `{ toolId: "rotate-pdf", parameters: { angle: 90, pages: "all" }, files: [{ fileId, filename, sizeBytes }] }`.
5. **Lifecycle Polling:** Poll `GET /api/v1/jobs/{job_id}` until reaching terminal state (`succeeded`, `failed`, `cancelled`, `expired`).
6. **Result Retrieval & Download:** Download output via `GET /api/v1/jobs/{job_id}/download`.
7. **Client Verification:** Verify `%PDF-` signature magic bytes on the received blob before triggering browser file save.
8. **Storage Cleanup:** Backend automatically purges intermediate and output files after 60 minutes (`FILE_RETENTION_MINUTES`).

---

## 6. Authentication, Authorization & Security Model

- **Security Boundaries:**
  - Files and jobs are addressed by 128-bit cryptographically random UUIDv4 identifiers.
  - The frontend never exposes secret tokens or backend service keys in browser code.
  - Uploaded documents are never stored in `localStorage` or `sessionStorage`.
  - Object URLs created with `URL.createObjectURL` are promptly revoked to prevent memory leaks.
  - No document metadata or file contents are emitted to external analytics.
  - Configuration of API endpoints is via `NEXT_PUBLIC_API_BASE_URL` (with fallback to `NEXT_PUBLIC_API_URL` and relative `/api/v1`).

---

## 7. Existing Defects & Integration Blockers

1. **Website Workspace Stub:** `website/app/workspace/page.tsx` is an unintegrated Phase 1 placeholder. It mocks execution status text and does not execute real API requests.
2. **Missing Discovery Routes:** Dedicated tool catalog route `/tools` and individual tool pages `/tools/[toolId]` do not exist.
3. **API Client Environment Variable:** `website/lib/api/client.ts` uses `NEXT_PUBLIC_API_URL`, whereas Phase 7 specification recommends `NEXT_PUBLIC_API_BASE_URL`. Both should be supported with fallback to `/api/v1`.
4. **Missing Polling & Download Helper:** The API client does not currently encapsulate polling backoff, cooperative cancellation, or binary download blob handling with signature verification.

---

## 8. Implementation Strategy

To satisfy Phase 7 acceptance criteria:
1. Update `website/lib/api/client.ts` and `types.ts` with polling helper, download helper, and `NEXT_PUBLIC_API_BASE_URL` support.
2. Add client-side validation utilities in `website/lib/validation.ts`.
3. Add tool catalog resolution utilities in `website/lib/catalog.ts` with explicit capability tracking.
4. Implement `/tools` searchable, filterable catalog route.
5. Implement dynamic `/tools/[toolId]` route supporting full interactive workspace for `rotate-pdf` and honest status guidance for other tools.
6. Upgrade `/workspace` to a complete interactive multi-tool workspace with file selection, parameter configuration, preflight review, live job tracking, and verified download.
7. Update site navigation (`Navbar` and `Footer`).
8. Add comprehensive unit, component, and integration tests in `website/tests/`.
9. Document the workspace architecture, API integration, testing strategy, and known limitations in `docs/`.
