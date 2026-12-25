# Startup-PDF — Phase 14 Security Audit Report

**Document ID:** SEC-PHASE-14-001  
**Project:** Startup-PDF  
**Date:** 2026-11-30  
**Scope:** Backend API, File Upload/Download, PDF Engines, Cryptographic Operations, Website & Mobile Configurations

> [!NOTE]
> This report documents an internal engineering security review of the source code and automated test suite. No external third-party penetration test has been performed.

---

## 1. Findings Summary

| Severity | Finding | Status | Resolution / Mitigation |
|---|---|---|---|
| **Critical** | Direct output artifact downloads (`outputFileId` from Phase 11–13 endpoints) failed with `404` when hitting `/jobs/{id}/download`, and `/files/{file_id}/download` did not exist. | **Resolved (Phase 14)** | Added `GET /api/v1/files/{file_id}/download` (strictly restricted to `category == "output"`, returning `403` for raw uploads), added output fallback in `jobs.py`, and updated `website/lib/api/client.ts`. Verified by E2E tests. |
| **High** | Backend lacked HTTP security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store`). | **Resolved (Phase 14)** | Added `security_headers_middleware` in `backend/app/main.py` and `website/next.config.mjs` headers (`poweredByHeader: false`). Verified by automated tests. |
| **Medium** | No multi-user authentication or per-user ownership ACL on uploaded/output UUIDs. | **Open (Documented)** | UUIDv4 storage IDs act as ephemeral unguessable capability tokens with 60-minute TTL; `/files/{id}/download` blocks raw upload downloads (`403`). Enterprise multi-tenant deployments require adding JWT/OAuth2 + ownership checks. |
| **Medium** | No HTTP rate limiting middleware on upload/processing endpoints. | **Open (Documented)** | Concurrency bounded by `MAX_CONCURRENT_JOBS=4`, `MAX_UPLOAD_SIZE_BYTES=50MB`, `PROCESSING_TIMEOUT_SECONDS=60`. Production deployment should place an API gateway / reverse proxy (e.g., Nginx/Cloudflare) rate limiter in front of Uvicorn. |
| **Low** | `CORSMiddleware` allows `allow_methods=["*"]` and `allow_headers=["*"]` with `allow_credentials=True`. | **Mitigated** | `CORS_ORIGINS` defaults strictly to localhost in dev and is configurable per-environment via `.env`. |

---

## 2. Verified Security Controls

- **Upload Validation (`upload.py`, `local_storage.py`):** Enforces 50 MB size limit (`413`), rejects 0-byte uploads (`400`), validates magic bytes (`%PDF-` + `%%EOF`, PKZIP for Office formats, JPEG/PNG headers) rather than trusting file extensions, and strips path traversal (`../../`) via `sanitize_filename()`.
- **PDF Active Content Safety (`inspection.py`):** Scans raw dictionaries/streams for `/JavaScript`, `/JS`, `/Launch`, `/EmbeddedFiles`, `/URI` statically without executing any scripts or macros. Macro-enabled Office uploads (`vbaProject.bin`) are refused.
- **Cryptographic Operations (`signatures.py`, `crypto.py`):** Private signing keys, passphrases, and PDF unlock passwords are held strictly in volatile memory during execution and never written to disk or logs. Visual signatures are explicitly distinguished from detached PKCS#7 CMS digital signatures.
- **Swagger/OpenAPI in Production (`main.py`):** `/docs` and `/redoc` are automatically disabled when `ENVIRONMENT=production`.
