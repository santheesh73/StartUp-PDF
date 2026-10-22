# Startup-PDF — Phase 7 Milestone Plan
## Full Online Website Workspace & End-to-End PDF Processing Experience

**Milestone ID:** MLS-PLN-007  
**Project:** Startup-PDF  
**Target Phase:** Phase 7 of 14 — Website Workspace & Online API Integration  
**Date:** 2026-10-22  
**Status:** APPROVED & IN EXECUTION  

---

## 1. Objectives

1. Build a production-grade online PDF workspace in Next.js App Router, TypeScript, and Tailwind CSS.
2. Directly integrate the Phase 6 backend REST endpoints (`/api/v1/files/upload`, `/api/v1/jobs`, `/api/v1/jobs/{job_id}`, `/api/v1/jobs/{job_id}/cancel`, `/api/v1/jobs/{job_id}/download`).
3. Connect the verified `rotate-pdf` processing pipeline from file selection to verified binary output download.
4. Provide a capability-aware tool discovery catalog covering all 33 canonical tools with honest execution badges.
5. Adhere to strict security, privacy, and accessibility (WCAG 2.2 AA) standards.

---

## 2. Deliverables

- **API & Client Services:** Enhanced `StartupPdfApiClient` with configurable `NEXT_PUBLIC_API_BASE_URL`, status polling with backoff, abort signal cancellation, and verified binary download with PDF header checks.
- **Client Validation Utilities:** Strict client-side validation for files (MIME, size, extensions) and tool parameters (angle, page ranges).
- **Tool Catalog Library:** Canonical catalog wrapper enriching each of the 33 tools with real capability status.
- **Pages & Routes:**
  - `/tools`: Searchable and filterable catalog.
  - `/tools/[toolId]`: Individual tool pages.
  - `/workspace`: Interactive PDF workspace.
- **Modular Workspace Components:** Tool header, file selector, settings editor, preflight review, lifecycle tracker, and result card.
- **Automated Tests:** Unit, component, and lifecycle integration tests in `website/tests/`.
- **Documentation Suite:** Architectural, integration, capability, and testing documentation in `docs/`.
