# Startup-PDF File Lifecycle & Retention Architecture

**Document ID:** ARC-FLC-001  
**Project:** Startup-PDF  
**Phase:** 2 of 14 — Shared Product Contracts, Tool Catalog, Design System & API Boundaries  
**Date:** 2026-10-18  

---

## 1. File Lifecycle Overview

Startup-PDF enforces a strict, privacy-first file lifecycle. Documents uploaded for online processing are treated as ephemeral artifacts with automatic time-to-live (TTL) expiration and zero persistent archiving.

```
[ Local Client File Selection ]
              │
              ▼
[ Client Validation (Size, Magic Bytes, Format) ]
              │
              ├── (Local Engine Feasible: Mobile/Browser) ──> [ Process In-Memory / Local Cache ] ──> [ Saved to Device ]
              │
              └── (Cloud Conversion Required)
                             │
                             ▼
              [ User Disclosure & Upload Consent ]
                             │
                             ▼
              [ Ephemeral Scratch Storage (UUID Dir) ]
                             │
                             ▼
              [ Server Validation & Engine Dispatch ]
                             │
                             ▼
              [ Output Artifact Generation ]
                             │
                             ▼
              [ Authorized Time-Limited Retrieval ]
                             │
                             ▼
              [ Automated Janitor Purge (Retention SLA) ]
```

---

## 2. Nine-Stage Lifecycle Protocol

1. **Client Selection:** User chooses document(s) via mobile file picker or website drop-zone.
2. **Pre-Flight Validation:** Client checks MIME type, file size bounds, and extension before network or memory allocation.
3. **Explicit Consent & Disclosure:** If the requested tool requires remote execution (e.g. `word-to-pdf`), the UI explicitly discloses that the file will be uploaded to our server and processed ephemerally.
4. **Secure Upload:** Uploaded to a per-job isolated directory identified by a cryptographic UUID. Client receives a temporary `fileId` token.
5. **Server Ingestion Validation:** Backend checks magic bytes (`%PDF-`, `PK\x03\x04`), verifies size limits, and scans against directory traversal.
6. **Engine Execution:** Sandboxed adapter executes the transformation within isolated process limits.
7. **Status Transparency:** Client polls `GET /api/v1/jobs/{job_id}` for truthful progress updates.
8. **Authorized Retrieval:** Result is made available via `GET /api/v1/jobs/{job_id}/result`. Download links expire automatically after a configured TTL.
9. **Janitor Expiration & Purge:** An automated cleanup task permanently deletes inputs, outputs, and temporary processing caches when retention duration elapses or upon job cancellation.

---

## 3. Configurable Policy Parameters

All operational thresholds are defined as configurable environment settings:

| Configuration Key | Default Value | Description |
|:---|:---:|:---|
| `MAX_UPLOAD_SIZE_BYTES` | `52428800` (50 MB) | Maximum permitted size for individual input files. |
| `MAX_BATCH_FILE_COUNT` | `20` | Maximum number of files in a single merge/convert batch. |
| `SCRATCH_RETENTION_MINUTES` | `60` | Duration before temporary input/output files are permanently deleted. |
| `RESULT_DOWNLOAD_TTL_MINUTES`| `15` | Window during which a signed download token remains valid. |
| `WORKER_TIMEOUT_SECONDS` | `120` | Maximum processing runtime before job is automatically terminated with `TIMEOUT`. |

---

## 4. Local Execution Safeguards

- **Mobile First:** Mobile app strictly avoids sending files over the network when tools support `local` execution (`merge-pdf`, `rotate-pdf`, `split-pdf`, `compress-pdf`, etc.).
- **Browser In-Memory:** In the Next.js web application, lightweight operations that support client-side WASM/JS (e.g. `pdf-lib`) execute in-browser without uploading to the backend.
- **Zero Document Logging:** Document filenames, binary contents, extracted text layers, and embedded metadata are never written to application log files.
