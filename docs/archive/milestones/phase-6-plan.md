# Startup-PDF — Phase 6 Master Implementation Plan
## Secure Online PDF Processing Backend, Job Lifecycle, File Storage, and API Integration

**Document ID:** MLS-PLN-006  
**Project:** Startup-PDF  
**Phase:** 6 of 14 — Secure Online Processing Backend & API Integration  
**Date:** 2026-10-22  
**Author:** Principal Backend Architect, Application Security Engineer, QA Automation Lead  
**Status:** APPROVED & UNDER IMPLEMENTATION  

---

## 1. Executive Summary & Repository Audit

### 1.1 Repository State Prior to Phase 6
- **Phase 1–2 (Foundation & Contracts):** Established the canonical 33-tool catalog (`contracts/tool-catalog.json`), the OpenAPI 3.1.0 contract (`contracts/openapi.yaml`), and initial FastAPI backend skeleton (`backend/app`).
- **Phase 3–5 (Mobile PDF Engine & Features):** Delivered a 100% offline pure-Dart ISO 32000-1 engine (`DartPdfEngine`) supporting 13 tools on Flutter mobile (`mobile/`). Mobile local operations are strictly decoupled from the backend and never upload user documents.
- **Backend Current State (`backend/`):**
  - FastAPI framework with Pydantic v2 schemas (`backend/app/schemas/`).
  - Baseline endpoints: `GET /health`, `GET /tools`, `POST /jobs`, `GET /jobs/{job_id}`, `GET /jobs/{job_id}/result`, `POST /jobs/{job_id}/cancel`.
  - In-memory `_job_store` dictionary without asynchronous job execution or actual PDF transformations.
  - `BaselinePdfEngine` in evaluation mode: rejects job execution honestly (`is_available = False`, `supports_tool = False`).
  - No file upload intake endpoint exists in the backend API or OpenAPI specification.
  - No file storage adapter or retention/lifecycle cleanup exists.
- **Website Current State (`website/`):**
  - Next.js 14 application with TypeScript API client (`website/lib/api/client.ts`).
  - Supports health, tools list, job creation, polling, result retrieval, and cancellation.
  - Lacks a file upload mechanism matching the backend contract.

### 1.2 Unresolved Decisions & Blockers Identified
1. **Engine Licensing Restriction:** `PyMuPDF` (`fitz`) is under **GNU AGPLv3**, which is strictly prohibited per `docs/security/dependency-licensing.md` (SEC-LIC-001). The backend engine must use permissive (MIT / BSD / Apache 2.0) libraries or a pure-Python ISO 32000-1 engine adapter.
2. **File Intake Mechanism:** The OpenAPI contract previously assumed pre-uploaded file UUID tokens but lacked an intake route. We must specify and implement a secure multipart upload endpoint (`POST /api/v1/files/upload`).
3. **Execution Model:** Long-running transformations must not block the asynchronous event loop. We will implement a bounded worker pool (`asyncio` background task worker with bounded semaphore concurrency) and document its deployment boundary.
4. **Temporary File Retention:** A private storage hierarchy with separate intake, scratch, and output directories and automated expiration pruning must be established.

---

## 2. Architecture & Design Principles

```
                  +---------------------------------------------------------+
                  |                   Client (Web / API)                    |
                  +---------------------------------------------------------+
                                 |                            ^
                      (1) Upload |                            | (5) Download
                          File   v                            |     Result
                  +-----------------------+          +-----------------------+
                  |  POST /v1/files/upload|          |  GET /v1/jobs/{id}/   |
                  +-----------------------+          |      download         |
                             |                       +-----------------------+
                             v                                    ^
                    +------------------+                          |
                    |  Storage Adapter |                          |
                    |  (Private Root)  |                          |
                    +------------------+                          |
                             |                                    |
                    (2) Submit Job (UUIDs)                        |
                             v                                    |
                  +-----------------------+                       |
                  |     POST /v1/jobs     |                       |
                  +-----------------------+                       |
                             |                                    |
                      Enqueues Job                                |
                             v                                    |
                  +-----------------------+                       |
                  |  Job State Machine &  |                       |
                  |    Worker Pool        |                       |
                  +-----------------------+                       |
                             |                                    |
                    (3) Executes Operation                        |
                             v                                    |
                  +-----------------------+                       |
                  | StandardPdfEngine     |                       |
                  | (ISO 32000-1 Adapter) |-----------------------+
                  | - Validation          | (4) Validated Output
                  | - Transformation      |
                  | - Re-parsing Check    |
                  +-----------------------+
```

### Core Tenets:
1. **Decoupled Mobile Isolation:** Mobile operations remain 100% offline. Zero remote fallback.
2. **Privacy by Default:** Uploaded documents are stored outside publicly served web directories with unguessable server-generated UUIDs.
3. **Permissive Licensing:** Zero AGPL/GPL dependencies. Permissive MIT/BSD-3-Clause engine architecture.
4. **Deep Structural Output Validation:** Never report `succeeded` until the generated output has been re-parsed and validated.
5. **Deterministic Lifecycle:** All uploads, scratch intermediates, and output artifacts have strict time-to-live (TTL) limits and guaranteed cleanup routines.

---

## 3. Detailed Work Breakdown & Milestones

### Milestone 6.1 — Core Storage & File Lifecycle Subsystem
- Create `backend/app/storage/` module with `FileStorage` abstract interface and `LocalStorage` implementation.
- Implement strict path traversal prevention, directory segregation (`uploads/`, `intermediates/`, `outputs/`), and atomic writes.
- Implement retention policy manager (`purge_expired()`) tracking file creation and expiration timestamps.
- Implement PDF content validation: magic byte verification (`%PDF-`), minimum header structure, and rejection of malformed or empty payloads.

### Milestone 6.2 — Job State Machine & Asynchronous Worker
- Formalize job state transitions in `backend/app/services/job_state.py`:
  - `queued` -> `processing` -> `succeeded` / `failed` / `cancelled`
  - `queued` -> `cancelled`
  - `succeeded` -> `expired`
- Implement legal transition enforcement rejecting illegitimate state mutations.
- Implement `JobService` with bounded worker queue (concurrency limit, job tracking, cancellation tokens).
- Implement idempotency key caching.

### Milestone 6.3 — Permissive ISO 32000-1 Backend PDF Engine Slice
- Implement `StandardPdfEngine` (`backend/app/engines/adapters/standard_engine.py`) implementing `BackendPdfEngine`.
- Vertical slice operation: **`rotate-pdf`** (90°, 180°, 270° clockwise rotation) and document inspection.
- Input validation: verifies PDF syntax, trailer, catalog, and page tree.
- Transformation: applies rotation updates to page dictionaries and rebuilds valid xref tables.
- Verification: re-opens and re-parses the output PDF to verify header, xref table, `/Rotate` dictionary entry, and page count invariant.

### Milestone 6.4 — API Endpoints & Contract Alignment
- Implement `POST /api/v1/files/upload` (bounded multipart upload with content sniffing).
- Implement `GET /api/v1/files/{file_id}/download` and `GET /api/v1/jobs/{job_id}/download` for safe file streaming with `Content-Disposition`.
- Update `backend/app/api/v1/endpoints/jobs.py` to integrate with `JobService` and `StandardPdfEngine`.
- Update `contracts/openapi.yaml` to include file upload and download specifications.

### Milestone 6.5 — Website API Client Alignment
- Update `website/lib/api/client.ts` to include `uploadFile(file: File | Blob)` and download URL helpers.
- Verify TypeScript types against updated OpenAPI schemas.

### Milestone 6.6 — Comprehensive Test Suite & Quality Verification
- Unit tests: state machine transitions, storage key generation, retention expiry, PDF parser/rotator.
- API tests: upload rejection (empty, oversized, non-PDF), job submission, status polling, cancellation, result download.
- End-to-end integration test: upload actual PDF fixture, create rotation job, process, download result, verify PDF invariants on the output.
- Static analysis: Ruff linting and Mypy strict typechecking.

### Milestone 6.7 — Architectural Documentation & Final Report
- Authored documents:
  - `docs/architecture/online-processing.md`
  - `docs/architecture/job-state-machine.md`
  - `docs/architecture/file-lifecycle.md`
  - `docs/security/backend-file-security.md`
  - `docs/security/authorization-model.md`
  - `docs/engineering/backend-testing.md`
  - `docs/milestones/phase-6-report.md`
