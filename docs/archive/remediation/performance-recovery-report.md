# Startup-PDF — Performance, Storage & Recovery Report

**Date:** 2026-11-30

## 1. Measured Processing Baselines (Phase 14 & 15)
- `rotate-pdf`: 4.17 ms (2p, 609 B), 18.46 ms (25p, 3.25 KB), 21.88 ms (100p, 11.88 KB, 175.3 KB peak memory).
- `compress-pdf` (25p): 2.47 ms; `pdf-to-pdfa` (25p): 1.53 ms; `accessibility/inspect` (25p): 1.36 ms; `compare-pdf` (25p): 26.04 ms.

## 2. Recovery & Expiration Verification
- **Process Restart Recovery:** Verified `JobService` instance B recovers queued/completed jobs persisted by instance A via SQLite WAL (`startup_pdf.db`).
- **Multi-Worker Claiming:** Verified atomic `BEGIN IMMEDIATE` claiming prevents duplicate execution across concurrent workers, and stale `processing` jobs recover up to `retry_count < 2`.
- **Expiration & Cleanup:** `LocalStorage.purge_expired()` + `JobRepository.purge_expired_jobs()` clean expired uploads, outputs, and job rows; intermediate scratch files are deleted in `finally:` blocks.
