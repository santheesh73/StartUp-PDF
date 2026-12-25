# Startup-PDF File Lifecycle & Retention Architecture
## Private Storage Segregation, Retention Policies, and Cleanup Invariants

**Document ID:** ARC-FLC-001  
**Project:** Startup-PDF  
**Phase:** 6 of 14 — Secure Online Processing Backend & API Integration  
**Date:** 2026-10-22  
**Status:** IMPLEMENTED AND VERIFIED  

---

## 1. File Lifecycle Overview

Startup-PDF enforces a strict, privacy-first file lifecycle. Documents uploaded for online processing are treated as ephemeral artifacts with automatic time-to-live (TTL) expiration and zero persistent archiving.

```
[ Client Document Upload ]
             │
             ▼
[ POST /api/v1/files/upload ] ──> [ Validate Size, Magic Bytes (%PDF-), EOF ]
             │
             ▼
[ Storage: uploads/{UUID}.bin ] ──> [ Store Private Metadata (.meta.json) ]
             │
             ▼
[ POST /api/v1/jobs ] ─────────> [ Reference File UUIDs ]
             │
             ▼
[ Engine Execution ] ──────────> [ intermediates/scratch_{UUID}.tmp ]
             │
             ▼
[ Validated Output ] ──────────> [ outputs/{UUID}.pdf ] + Scratch Cleaned
             │
             ▼
[ GET /jobs/{id}/download ] ───> [ Stream with Content-Disposition ]
             │
             ▼
[ Retention Janitor (TTL) ] ───> [ Permanent Unlink from Filesystem ]
```

---

## 2. Storage Segregation

The storage layer (`backend/app/storage/local_storage.py`) enforces strict directory separation:

1. **`uploads/` (`STORAGE_DIR/uploads`):** Original client documents. Stored as `{file_id}.bin` with server-generated UUIDs. Client filenames are never used as filesystem paths.
2. **`intermediates/` (`STORAGE_DIR/intermediates`):** Temporary scratch files allocated during engine processing. Guaranteed cleanup in `finally` blocks upon success, failure, or cancellation.
3. **`outputs/` (`STORAGE_DIR/outputs`):** Validated output artifacts. Stored as `{output_file_id}.pdf`. Streamed only via authorized download endpoints.
4. **No Public Static Exposure:** Storage directories are never served as static assets. Direct URL access without API validation is structurally impossible.

---

## 3. Retention Policies & Janitor Pruning

- **Upload TTL (`FILE_RETENTION_MINUTES`, default: 60 minutes):** Input documents expire 60 minutes after intake.
- **Output Artifact TTL (`FILE_RETENTION_MINUTES`, default: 60 minutes):** Result documents expire 60 minutes after generation.
- **Janitor Purge (`LocalStorage.purge_expired()` / `JobService.purge_expired_jobs()`):** Sweeps registry and filesystem, unlinks expired artifacts, and transitions jobs from `succeeded` to `expired`.
- **Non-Destructive Invariance:** Processing operations strictly open input files in read-only mode and write to separate intermediate paths. The original uploaded file is never modified or overwritten during processing.

---

## 4. Forensic Media Disclosure

*Compliance Notice:* Deletion from application-managed storage unlinks file handles and frees disk blocks within the host filesystem. It does not provide cryptographic shredding or forensic overwriting across underlying physical flash controllers, operating system swap, or infrastructure snapshots. Public deployments requiring HIPAA or DoD 5220.22-M sanitization must enforce block-level encryption (LUKS / dm-crypt) across ephemeral volumes.
