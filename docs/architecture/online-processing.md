# Startup-PDF — Online PDF Processing Architecture
## Backend Subsystem, Job Lifecycle, File Storage, and API Boundaries

**Document ID:** ARC-ONL-001  
**Project:** Startup-PDF  
**Phase:** 6 of 14 — Secure Online Processing Backend & API Integration  
**Date:** 2026-10-22  
**Author:** Principal Backend Architect, Application Security Engineer  
**Status:** IMPLEMENTED AND VERIFIED  

---

## 1. Subsystem Architecture Overview

The Startup-PDF online processing backend provides a secure, asynchronous, resource-bounded runtime for PDF transformations requested via the web application workspace or authorized API clients.

```
                           [ Web / API Client ]
                                   │
              ┌────────────────────┴────────────────────┐
              │ 1. POST /files/upload                   │ 2. POST /jobs
              ▼                                         ▼
   ┌──────────────────────┐                  ┌──────────────────────┐
   │ Fast API Upload Path │                  │ Fast API Jobs Path   │
   └──────────┬───────────┘                  └──────────┬───────────┘
              │                                         │
              ▼                                         ▼
   ┌──────────────────────┐                  ┌──────────────────────┐
   │ FileStorage Adapter  │                  │ JobService & Worker  │
   │ (LocalStorage)       │                  │ - State Machine      │
   │ - uploads/           │                  │ - Bounded Semaphore  │
   │ - intermediates/     │                  │ - Idempotency Cache  │
   │ - outputs/           │                  └──────────┬───────────┘
   └──────────────────────┘                             │
              ▲                                         │ Dispatches
              │                                         ▼
              │ Validated Outputs            ┌──────────────────────┐
              └──────────────────────────────│ StandardPdfEngine    │
                                             │ (ISO 32000-1 Pure Py)│
                                             └──────────────────────┘
```

### Architectural Separation:
- **API Routes (`app/api/v1/endpoints/`):** Thin controllers handling HTTP protocol, serialization, and status codes. Business logic is strictly delegated.
- **Request / Response Schemas (`app/schemas/`):** Strongly typed Pydantic models with validation bounds.
- **Storage Layer (`app/storage/`):** `FileStorage` interface with `LocalStorage` adapter, providing segregated storage, atomic writes, and retention pruning.
- **Service Orchestration (`app/services/`):** `JobService` coordinating job submission, in-process worker pool, cancellation, idempotency, and state transitions.
- **Engine Layer (`app/engines/`):** Abstract `BackendPdfEngine` interface and concrete `StandardPdfEngine` adapter providing ISO 32000-1 parsing, page manipulation, and deep output validation.

---

## 2. API Contract & Endpoints

| Endpoint | Method | Status | Role & Invariants |
|:---|:---:|:---:|:---|
| `/api/v1/health` | `GET` | 200 | Returns service health, version, and engine status without leaking internal topology. |
| `/api/v1/tools` | `GET` | 200 | Returns the canonical 33-tool catalog matching `contracts/tool-catalog.json`. |
| `/api/v1/files/upload` | `POST` | 201 | Bounded multipart PDF upload. Rejects empty files (400) and oversized files (413). |
| `/api/v1/jobs` | `POST` | 202 | Submits an asynchronous processing job. Validates tool support and input file references. |
| `/api/v1/jobs/{job_id}` | `GET` | 200 | Retrieves current lifecycle state, monotonic progress (0–100%), and timestamps. |
| `/api/v1/jobs/{job_id}/result`| `GET` | 200 | Returns output metadata and time-limited download URL. Rejects incomplete jobs with 409 Conflict. |
| `/api/v1/jobs/{job_id}/download`| `GET` | 200 | Streams binary output artifact with `Content-Disposition: attachment`. Prevents directory traversal. |
| `/api/v1/jobs/{job_id}/cancel`| `POST` | 200 | Aborts queued or running jobs. Preserves terminal state idempotently. |

---

## 3. Asynchronous Worker & Concurrency Boundaries

To ensure that heavy document transformations do not block the asynchronous event loop:
1. **Bounded Worker Pool:** Execution is regulated via `asyncio.Semaphore(settings.MAX_CONCURRENT_JOBS)` (default: 4 concurrent jobs). Excess requests remain queued without overwhelming server memory.
2. **Processing Timeout:** Every transformation is constrained by `asyncio.timeout(settings.PROCESSING_TIMEOUT_SECONDS)` (default: 60s). Stalled or adversarial operations fail safely with structured `PROCESSING_TIMEOUT`.
3. **Cooperative Task Cancellation:** Active tasks track `asyncio.Task` handles and respond to cancellation signals, immediately purging intermediate scratch artifacts.
4. **Process Restart & Durability Trade-Offs:** The Phase 6 implementation uses an in-process worker mechanism with filesystem metadata persistence. Jobs and files are tracked locally; multi-node deployment will require an external message broker (e.g. Redis/Celery) in future scaling phases.

---

## 4. Real Engine Integration: StandardPdfEngine

Startup-PDF enforces strict licensing boundaries: **MuPDF and Ghostscript are permanently rejected due to AGPLv3 viral copyleft**.

`StandardPdfEngine` is an in-tree, 100% permissive pure-Python ISO 32000-1 engine adapter implementing the initial vertical slice:
- **Operation:** **`rotate-pdf`** (90°, 180°, 270°, 360° clockwise page rotation).
- **Page Selection:** Supports rotating all pages or a targeted subset of pages.
- **Syntax Resolution:** Resolves indirect objects, `/Catalog`, `/Pages` hierarchy, and `/Page` dictionaries.
- **Deep Invariant Verification:** Output documents are re-opened and re-parsed prior to job completion. If the output page count differs from input or `/Rotate` values fail to match expectations, the job is marked `FAILED` with `OutputValidationError`.
