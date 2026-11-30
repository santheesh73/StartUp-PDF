# Startup-PDF — Phase 14 Architecture Audit

**Document ID:** ARCH-PHASE-14-001  
**Project:** Startup-PDF  
**Date:** 2026-11-30  
**Branch:** `feat/phase-14-production-release-hardening`

---

## 1. Current Architecture & Repository Structure

Startup-PDF is a multi-platform, privacy-first PDF productivity monorepo:
- `contracts/`: Canonical source of truth (`tool-catalog.json` with 33 tools across 8 categories, `openapi.yaml`).
- `backend/`: FastAPI Python 3.11+ REST processing service (`app/api/v1/`, `app/engines/`, `app/services/`, `app/storage/`).
- `website/`: Next.js 14 App Router TypeScript workspace (`app/`, `components/workspace/`, `lib/api/`).
- `mobile/`: Flutter/Dart offline-first application (`lib/features/`, `lib/services/pdf/`, `lib/domain/`, `test/`).
- `scripts/`: Contract validation (`validate_catalog.py`) and SBOM generation (`generate_sbom.py`).
- `docs/`: Phase 1–14 engineering audits, test reports, and release artifacts.

---

## 2. Application & Backend Boundaries

| Subsystem | Status | Key Boundaries & Findings |
|---|---|---|
| **Shared Contracts** | Implemented & Verified | `contracts/tool-catalog.json` (33 tools, 8 categories) and `contracts/openapi.yaml` validated by `validate_catalog.py`. |
| **FastAPI Backend** | Implemented & Verified | Stateless REST endpoints (`/upload`, `/files/{id}/download`, `/jobs`, `/documents/*`, `/signatures/*`, `/optimization/*`, `/health/*`). In-memory `JobService` (`dict` + `asyncio.Semaphore`), filesystem-backed `LocalStorage`. |
| **PDF Engine Architecture** | Implemented & Verified | Pure-Python ISO 32000-1 `StandardPdfEngine` (14 tools), `ConversionManager` (10 converters), `PdfCompressionEngine`, `PdfArchivalEngine`, `PdfAccessibilityEngine`, `PdfSignatureEngine`, `PdfComparisonEngine`, `OcrEngineAdapter`. |
| **Next.js Website** | Implemented & Verified | 44 static/SSG routes compiled cleanly (`npm run build`). Typed `StartupPdfApiClient` with PDF header validation, correlation IDs, and abort support. |
| **Flutter Mobile** | Implemented & Partially Verified | Pure-Dart offline `DartPdfEngine` (18 canonical tools) + Riverpod/go_router UI. Native `android/` and `ios/` platform runners have not yet been generated (`flutter create`), and Flutter SDK is absent on this Windows host. |

---

## 3. Data Flow & File Lifecycle

1. **Mobile (Offline-First):** Files are selected locally, processed in-app by `DartPdfEngine`, and written to a new output path leaving the original document untouched. Zero network calls occur.
2. **Website -> Backend (Online):**
   - User selects a file in browser -> explicit upload to `POST /api/v1/files/upload` -> stored as `<uuid>.bin` + `<uuid>.meta.json` in `storage/uploads/` with 60-minute TTL.
   - Asynchronous jobs (`POST /api/v1/jobs`) or synchronous endpoints (`/optimization/*`, `/signatures/*`, `/documents/*`) write outputs to `storage/outputs/<uuid>.bin`.
   - Outputs are downloaded via `GET /api/v1/jobs/{id}/download` or `GET /api/v1/files/{id}/download` (Phase 14 fix) with `X-Content-Type-Options: nosniff` and `Cache-Control: no-store`.

---

## 4. Major Technical Debt & Remaining Risks

1. **In-Memory Job Store (`JobService`):** `_job_store` and `_idempotency_store` live in process memory. Horizontal scaling (`--workers > 1`) or container restarts lose active job state; requires Redis + PostgreSQL for multi-worker production scale.
2. **No Multi-Tenant User Authentication:** Access to uploaded/output artifacts relies on unguessable UUIDv4 tokens with 60-minute expiration rather than user login + ownership ACLs.
3. **Backend vs. Catalog Parity Gap:** `merge-pdf`, `split-pdf`, `page-numbers`, `watermark`, `crop-pdf`, and `pdf-to-jpg` are implemented in Mobile `DartPdfEngine`, but `StandardPdfEngine` on the backend returns `ENGINE_UNDER_EVALUATION` if invoked via `/api/v1/jobs`.
4. **Native Mobile Shells & Tooling:** `mobile/android/` and `mobile/ios/` folders do not exist yet, and external OCR (`tesseract`) / LibreOffice binaries are optional host dependencies.
