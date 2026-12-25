# Startup-PDF API Contracts & Integration Boundaries

**Document ID:** ARC-API-001  
**Project:** Startup-PDF  
**API Version:** v1 (`/api/v1`)  
**Specification:** OpenAPI 3.1 (`contracts/openapi.yaml`)  
**Phase:** 2 of 14 — Shared Product Contracts, Tool Catalog, Design System & API Boundaries  
**Date:** 2026-10-18  

---

## 1. Architectural Scope & Principles

The Startup-PDF API service provides online PDF processing capabilities for the Next.js web application and opt-in remote workflows in the mobile application.

### Key Architectural Tenets
1. **Offline Isolation:** Mobile local processing NEVER depends on this API. Offline-capable operations (e.g. merge, rotate, compress) run directly on-device via native PDFium C++ FFI.
2. **Explicit User Disclosure:** The client UI must clearly notify users whenever a workflow requires uploading a document to the server (e.g., Office to PDF conversions).
3. **No Arbitrary Local File Paths:** The server never accepts client-side absolute paths (e.g. `C:\Users\...` or `/data/...`). Input files are referenced strictly by server-issued UUID tokens from isolated scratch storage.
4. **Time-Limited Output Access:** Results are exposed via time-limited, signed URLs or streaming tokens that expire with the job lifecycle SLA. Permanent public download links are strictly prohibited.
5. **Privacy-Preserving Structured Errors:** Error responses communicate clear machine-readable codes and safe messages without leaking filesystem paths, stack traces, user credentials, or document content fragments.

---

## 2. API Endpoints Specification

### 2.1 Service Health
`GET /api/v1/health`
- **Purpose:** Verifies operational readiness of the API gateway and underlying containerized PDF engines.
- **Headers:** None required.
- **Response `200 OK`:**
  ```json
  {
    "status": "healthy",
    "version": "1.0.0",
    "timestamp": "2026-10-18T12:00:00Z",
    "engines": {
      "baseline": "available",
      "pikepdf": "under_evaluation",
      "libreoffice": "planned"
    }
  }
  ```
- **Response `503 Service Unavailable`:** Returned if essential backend workers or storage tiers are unavailable.

---

### 2.2 Tool Discovery
`GET /api/v1/tools`
- **Purpose:** Exposes the canonical tool catalog subset and execution capabilities for client navigation and validation.
- **Response `200 OK`:**
  ```json
  {
    "count": 33,
    "tools": [
      {
        "id": "merge-pdf",
        "name": "Merge PDF",
        "category": "organize",
        "route": "/tools/merge-pdf",
        "executionModes": ["local", "browser", "server"],
        "requiresNetwork": false,
        "status": "in_development"
      }
    ]
  }
  ```

---

### 2.3 Job Creation
`POST /api/v1/jobs`
- **Purpose:** Queues an asynchronous or synchronous processing job.
- **Headers:**
  - `Idempotency-Key` (Optional string): Guarantees deduplicated job creation on client retry.
  - `X-Correlation-ID` (Optional string): Distributed tracing identifier.
- **Request Body (`JobRequest`):**
  ```json
  {
    "toolId": "merge-pdf",
    "parameters": {
      "preserveBookmarks": true
    },
    "files": [
      {
        "fileId": "123e4567-e89b-12d3-a456-426614174000",
        "filename": "chapter1.pdf",
        "sizeBytes": 1048576,
        "contentType": "application/pdf"
      },
      {
        "fileId": "223e4567-e89b-12d3-a456-426614174001",
        "filename": "chapter2.pdf",
        "sizeBytes": 2097152,
        "contentType": "application/pdf"
      }
    ]
  }
  ```
- **Responses:**
  - `202 Accepted`: Job accepted into `queued` state.
  - `400 Bad Request`: Unknown tool ID, invalid options, or malformed parameters.
  - `413 Payload Too Large`: Total input file size exceeds configured limits (e.g. 50MB).
  - `422 Unprocessable Entity`: Validation failure on required schema fields.

---

### 2.4 Job Status Polling
`GET /api/v1/jobs/{job_id}`
- **Purpose:** Retrieves the current state and progress of a processing job.
- **Path Parameter:** `job_id` (UUID).
- **Responses:**
  - `200 OK`: Returns current `JobResponse` object.
  - `404 Not Found`: Job does not exist or has passed the retention expiration window.

---

### 2.5 Result Retrieval
`GET /api/v1/jobs/{job_id}/result`
- **Purpose:** Retrieves the finalized output document metadata and authorized download mechanism.
- **Responses:**
  - `200 OK`:
    ```json
    {
      "jobId": "123e4567-e89b-12d3-a456-426614174000",
      "status": "succeeded",
      "result": {
        "outputFileId": "323e4567-e89b-12d3-a456-426614174002",
        "filename": "merged_document.pdf",
        "sizeBytes": 3145728,
        "downloadUrl": "/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000/result",
        "mimeType": "application/pdf",
        "expiresAt": "2026-10-18T13:00:00Z"
      }
    }
    ```
  - `404 Not Found`: Job does not exist or output artifact has been purged.
  - `409 Conflict`: Job is still `queued` or `processing`, or ended in `failed`/`cancelled`.

---

### 2.6 Job Cancellation
`POST /api/v1/jobs/{job_id}/cancel`
- **Purpose:** Terminates an active or queued job and triggers immediate intermediate cleanup.
- **Responses:**
  - `200 OK`: Job transitioned to `cancelled` state (or returns existing terminal state).
  - `404 Not Found`: Job does not exist.

---

## 3. Standard Structured Error Format

All error responses across HTTP 4xx and 5xx adhere strictly to the following contract:

```json
{
  "code": "FILE_TOO_LARGE",
  "message": "The uploaded document exceeds the 50 MB server processing limit.",
  "details": {
    "maxSizeBytes": 52428800,
    "actualSizeBytes": 68157440
  },
  "correlationId": "req-9c8b7a6f-5432-10fe",
  "retryable": false
}
```

### Standard Error Codes
| Code | HTTP Status | Description | Retryable |
|:---|:---:|:---|:---:|
| `BAD_REQUEST` | 400 | Malformed request or invalid parameters | No |
| `TOOL_UNDER_EVALUATION` | 400 | Tool is recognized but engine is under evaluation | No |
| `UNSUPPORTED_TOOL` | 400 | Tool ID not in canonical catalog | No |
| `FILE_TOO_LARGE` | 413 | Document exceeds upload threshold | No |
| `VALIDATION_ERROR` | 422 | Schema validation failed on input | No |
| `JOB_NOT_FOUND` | 404 | Job does not exist or expired | No |
| `JOB_NOT_READY` | 409 | Result requested before job completed | Yes (after delay) |
| `JOB_CANCELLED` | 409 | Operation requested on cancelled job | No |
| `RATE_LIMITED` | 429 | Too many requests from client | Yes (backoff) |
| `INTERNAL_ERROR` | 500 | Unexpected server condition (sanitized) | Yes |
| `SERVICE_UNAVAILABLE` | 503 | Engine worker or backend unreachable | Yes |
