# Startup-PDF — Phase 14 Privacy & Data Retention Audit

**Document ID:** PRIV-PHASE-14-001  
**Project:** Startup-PDF  
**Date:** 2026-11-30

---

## 1. Privacy-First Verification

1. **Offline-First Mobile Execution:** Verified in `mobile/lib/services/pdf/adapters/dart_pdf_engine.dart` that all 18 local mobile tools execute strictly on-device with zero network calls or silent cloud fallbacks.
2. **No Silent Uploads:** Website workspace components require explicit user file selection and action initiation (`Upload & Process`) before transmitting documents to `NEXT_PUBLIC_API_BASE_URL`.
3. **Retention & Cleanup:**
   - Uploaded inputs and processed outputs are stored in isolated UUID-keyed files (`storage/uploads/`, `storage/outputs/`) with `FILE_RETENTION_MINUTES = 60` (`expires_at` recorded in `.meta.json`).
   - `LocalStorage.purge_expired()` removes expired binaries and metadata descriptors, and is now automatically invoked during backend startup (`main.py` lifespan).
   - Intermediate scratch files are cleaned up immediately after job execution (`cleanup_intermediate`).
4. **No Content or Secret Logging:** Inspected `backend/app/core/logging.py` and endpoint handlers; logs record only filenames, byte counts, `fileId`/`jobId` UUIDs, and correlation IDs — never document text, passwords, or private keys.
5. **Telemetry & AI Providers:** Zero third-party analytics SDKs, tracking pixels, or telemetry beacons exist in `website/` or `mobile/`. AI tools (`ai-summarizer`, `translate-pdf`) remain `planned` with explicit privacy consent gates documented in `website/app/privacy/page.tsx`.
