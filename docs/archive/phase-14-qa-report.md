# Startup-PDF — Phase 14 Quality Assurance & Regression Report

**Document ID:** QA-PHASE-14-001  
**Project:** Startup-PDF  
**Date:** 2026-11-30

---

## 1. Test Execution Summary

- **Backend (`pytest`):** **141 passed, 0 failed** (including 5 new Phase 14 E2E & security tests in `backend/tests/test_phase14_e2e_production.py`).
  - Note: `-p no:schemathesis` was passed locally because the global Python 3.14 `hypothesis` native DLL is blocked by Windows Application Control policy on this host.
- **Website (`vitest`):** **106 passed, 0 failed** across 11 test suites (`tests/api-client.test.ts`, `catalog.test.ts`, `contracts.test.ts`, `conversions.test.ts`, `cross-platform-parity.test.ts`, `phase11.test.ts`, `phase12.test.ts`, `phase13_optimization_accessibility.test.ts`, `validation.test.ts`, `workspace-lifecycle.test.ts`, `workspace.test.ts`).
- **Website Build (`next build`):** **44/44** static pages built cleanly.
- **Contracts (`validate_catalog.py`):** **33/33** canonical tools and **8/8** categories validated cleanly.

---

## 2. E2E & Negative Scenarios Verified in Phase 14

1. **Multi-Page Job Lifecycle:** Upload -> `rotate-pdf`, `remove-pages`, `extract-pages`, `organize-pages` -> poll -> download -> verify `%PDF-` & `%%EOF` & `X-Content-Type-Options: nosniff`.
2. **Direct Artifact Download Fix:** Verified `compress-pdf` and `pdf-to-pdfa` output downloads via both `GET /api/v1/files/{outputFileId}/download` and `GET /api/v1/jobs/{outputFileId}/download`.
3. **Upload Protection:** Verified `GET /api/v1/files/{uploadFileId}/download` returns `403 Forbidden` (`FORBIDDEN_DOWNLOAD`).
4. **Negative Upload Validation:** Verified 0-byte upload (`400 EMPTY_FILE`), non-PDF payload (`400 INVALID_PDF`), and path traversal (`../../etc/evil.pdf` sanitized to `evil.pdf`).
5. **Health Probes & Security Headers:** Verified `/api/v1/health`, `/api/v1/health/live`, `/api/v1/health/ready`, and response security headers.
