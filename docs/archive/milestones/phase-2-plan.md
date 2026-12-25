# Startup-PDF — Phase 2 Master Implementation Plan

**Document ID:** MLS-PLN-002  
**Project:** Startup-PDF  
**Phase:** 2 of 14 — Shared Product Contracts, Tool Catalog, Design System & API Boundaries  
**Date:** 2026-10-18  
**Author:** Antigravity Principal Architecture & Engineering Team  
**Status:** In Progress  

---

## 1. Executive Summary & Objectives

Phase 2 establishes the canonical product and technical foundations connecting the **Flutter mobile application**, the **Next.js website**, and the **FastAPI online processing backend**. Rather than implementing ad-hoc tool behaviors, Phase 2 locks down:

1. **One Canonical 33-Tool Catalog (`contracts/tool-catalog.json`)**: Definitive schemas, categories, capabilities, execution modes (`local`, `browser`, `server`, `hybrid`), and honest lifecycle statuses.
2. **Versioned OpenAPI 3.1 & Schema Contracts (`contracts/openapi.yaml`, `contracts/schemas/`)**: Standardized endpoints for `/health`, `/tools`, `/jobs`, `/jobs/{id}`, `/jobs/{id}/cancel`, and `/jobs/{id}/result` with a consistent structured error schema.
3. **Formal State Machine & File Lifecycle Specifications**: Deterministic transitions for `queued`, `processing`, `succeeded`, `failed`, `cancelled`, and `expired`, with privacy-first temporary file retention rules.
4. **Shared Design System Foundations**: Neutral, high-contrast, accessible visual language implemented across Next.js Tailwind primitives and Flutter Material 3 design tokens.
5. **Decoupled API Client Boundaries**: Type-safe clients for Web and Mobile with strict separation between offline-first local execution and opt-in remote processing.
6. **Multi-Tier Test and Validation Harness**: Automated contract validators, TypeScript types, Dart models, and Pydantic schemas.

---

## 2. Phase 1 Audit & Pre-existing State

### 2.1 Preserved Decisions
- **Decoupled Architecture:** Mobile remains 100% offline-capable for local tools with zero reliance on the backend.
- **Engine Strategy:** Native PDFium C++ via FFI for mobile rendering and transformations; `pikepdf`/QPDF and sandboxed LibreOffice for server processing. AGPL libraries (MuPDF, Ghostscript) remain strictly prohibited.
- **Privacy Core:** Zero silent network calls; zero persistent document retention; credentials/passwords never logged.

### 2.2 Inconsistencies & Deficiencies Identified in Phase 1
1. **Tool Categorization Discrepancy:** Phase 1 grouped tools into 7 loose categories, placing `scan-to-pdf` under `organize`, `ocr-pdf` under `optimize`, `pdf-to-pdfa` under `convert_from_pdf`, and `pdf-to-markdown` under `intelligence`. Phase 2 aligns exactly with the 8 canonical product categories specified in the Phase 2 master mandate (`organize`, `optimize`, `convert-to-pdf`, `convert-from-pdf`, `edit`, `security`, `scan`, `ai`).
2. **Job State Mismatch:** Phase 1 used `pending`/`completed`, whereas Phase 2 specifies `queued`, `processing`, `succeeded`, `failed`, `cancelled`, and `expired`.
3. **Missing Result Route Contract:** `GET /api/v1/jobs/{job_id}/result` was absent from Phase 1 OpenAPI specifications.
4. **Error Response Schema Incompleteness:** Error format lacked correlation IDs and retryability indicators.
5. **Client Boundaries & UI Primitives:** Next.js and Flutter lacked shared design tokens, drop-zone foundations, category navigation, and decoupled API service abstractions.

---

## 3. Work Breakdown Structure

| Step | Work Item | Deliverables | Target Status |
|:---|:---|:---|:---|
| **Step 1** | **Audit & Planning** | `docs/milestones/phase-2-plan.md` | Completed |
| **Step 2** | **Canonical Tool Catalog** | `contracts/tool-catalog.json`, `contracts/schemas/tool-item.json`, `contracts/schemas/tool-catalog.json`, `docs/product/tool-inventory.md` | Pending |
| **Step 3** | **OpenAPI & Contract Schemas** | `contracts/openapi.yaml`, `contracts/schemas/job-request.json`, `contracts/schemas/job-response.json`, `contracts/schemas/error-response.json`, `contracts/schemas/health-response.json` | Pending |
| **Step 4** | **Architecture Documentation** | `docs/architecture/api-contracts.md`, `docs/architecture/file-lifecycle.md`, `docs/architecture/job-state-machine.md`, `docs/security/online-processing-security.md` | Pending |
| **Step 5** | **Design Tokens & UI Foundations** | `docs/product/design-system.md`, `docs/product/interaction-guidelines.md`, `website/tailwind.config.ts`, `website/components/ui/`, `mobile/lib/app/theme/` | Pending |
| **Step 6** | **API Client Boundaries** | `website/lib/api/`, `mobile/lib/services/api/`, `backend/app/schemas/`, `backend/app/api/v1/` | Pending |
| **Step 7** | **Validation & Verification Harness** | Contract integrity test scripts, Pytest, Vitest, Dart unit tests | Pending |
| **Step 8** | **Phase 2 Completion Report & Git Sync** | `docs/milestones/phase-2-report.md`, Git commit & push to `origin/main` | Pending |

---

## 4. Identified Blockers & Technical Risks

1. **Host OS Windows Command Prompt Clearance:** Interactive terminal commands may require operator confirmation. All validation logic will be provided via standalone runnable scripts and CI definitions.
2. **Offline-First Preservation:** Web and mobile clients must strictly prevent routing local-feasible tools (such as Merge or Rotate) to the backend unless the user explicitly invokes server-based flows.
3. **License Integrity:** No AGPL or GPL-licensed components may be introduced into the client or server contracts.
