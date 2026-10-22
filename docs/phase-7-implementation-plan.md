# Startup-PDF — Phase 7 Implementation Plan
## Full Online Website Workspace & End-to-End PDF Processing Experience

**Plan ID:** MLS-PLN-007  
**Project:** Startup-PDF  
**Target Phase:** Phase 7 of 14 — Website Workspace & Online API Integration  
**Date:** 2026-10-22  
**Status:** APPROVED & IN EXECUTION  

---

## 1. Implementation Goals

1. **Production-Ready Online PDF Workspace:** Build an intuitive, accessible, and high-performance PDF manipulation interface using Next.js App Router, TypeScript, and Tailwind CSS.
2. **Contract-First Real Backend Integration:** Directly connect to the Phase 6 backend (`/api/v1/files/upload`, `/api/v1/jobs`, `/api/v1/jobs/{job_id}`, `/api/v1/jobs/{job_id}/cancel`, `/api/v1/jobs/{job_id}/download`).
3. **Honest Capability-Aware Tool Discovery:** Showcase all 33 canonical tools while strictly separating online-verified tools (`rotate-pdf`), mobile-offline available tools, and planned tools.
4. **End-to-End Lifecycle Tracking:** Implement honest status updates (`queued`, `processing`, `succeeded`, `failed`, `cancelled`, `expired`), backoff polling, cooperative cancellation, and post-completion download.
5. **Client-Side Security & Output Validation:** Inspect file signatures (`%PDF-`), sanitize filenames, avoid storing sensitive documents in browser storage, and ensure WCAG 2.2 AA accessibility.

---

## 2. Planned Changes & Architecture

### Workstream 1: API Client & Transport Layer
- **File:** `website/lib/api/client.ts` & `website/lib/api/types.ts`
- **Enhancements:**
  - Support `NEXT_PUBLIC_API_BASE_URL` with fallback to `NEXT_PUBLIC_API_URL` and `/api/v1`.
  - Add `pollJobStatus()` method with configurable interval (default: 1.5s), backoff, timeout, and signal cancellation.
  - Add `downloadJobOutput()` method that handles binary streaming, verifies the `%PDF-` header signature, and returns a verified Blob with sanitized filename.
- **File:** `website/lib/validation.ts` (New)
  - Pure functions for client-side file size, MIME type, rotation angle, and page range validations.
  - Verification of binary PDF magic bytes.

### Workstream 2: Tool Catalog & Capability Mapping
- **File:** `website/lib/catalog.ts` (New)
  - Loads canonical tools from `contracts/tool-catalog.json`.
  - Enriches catalog items with precise execution capability:
    - `online_ready`: `rotate-pdf`
    - `mobile_offline`: `merge-pdf`, `split-pdf`, `remove-pages`, `extract-pages`, `organize-pages`, `compress-pdf`, `jpg-to-pdf`, `pdf-to-jpg`, `page-numbers`, `watermark`, `crop-pdf`, `scan-to-pdf`
    - `planned`: remaining 20 tools
  - Helpers for category grouping, text search, and route resolution.

### Workstream 3: Dedicated Routes & Navigation
- **Routes:**
  - `website/app/tools/page.tsx` (New): Searchable and filterable tool catalog with honest execution mode badges.
  - `website/app/tools/[toolId]/page.tsx` (New): Dedicated tool page dynamically presenting either the interactive online workspace (for `rotate-pdf`), mobile instructions (for mobile-offline tools), or planned status roadmap.
  - `website/app/workspace/page.tsx` (Update): Unified workspace supporting tool selection, input intake, parameter configuration, preflight review, asynchronous job execution, progress visualization, cancellation, and verified output download.
- **Layout & Navigation:**
  - `website/components/layout/navbar.tsx`: Add "Tools" (`/tools`) and "Workspace" (`/workspace`) navigation items.
  - `website/components/layout/footer.tsx`: Update footer links.

### Workstream 4: Modular Workspace Components
- **Directory:** `website/components/workspace/`
  - `tool-header.tsx`: Tool title, category, description, execution mode, and navigation.
  - `file-selector.tsx`: Drag & drop file intake, file list, file details, and validation warnings.
  - `rotate-settings.tsx`: Rotation angle (90°, 180°, 270°) and page subset selector ("All" or specific pages).
  - `preflight-review.tsx`: Summary of document and settings before dispatch.
  - `job-lifecycle-tracker.tsx`: Real-time status display (`queued`, `processing`, `succeeded`, `failed`, `cancelled`, `expired`), progress bar, and cancellation trigger.
  - `job-result-card.tsx`: Output descriptor, size, verified download button, and reset action.

### Workstream 5: Testing & Verification
- **Unit & Contract Tests:**
  - `website/tests/validation.test.ts`: Test file validation, angle/pages validation, and PDF header detection.
  - `website/tests/catalog.test.ts`: Verify 33 tools resolution, category counts, and capability classification.
  - `website/tests/api-client.test.ts`: Verify upload, createJob, pollJobStatus, cancelJob, and downloadJobOutput.
  - `website/tests/workspace-lifecycle.test.ts`: Test mock job progression, terminal state transitions, cancellation, and download verification.
- **Verification Commands:**
  - `npm run typecheck`
  - `npm run lint`
  - `npm test`
  - `npm run build`

### Workstream 6: Documentation
- `docs/phase-7-audit.md` (Audit summary)
- `docs/phase-7-implementation-plan.md` (This document)
- `docs/milestones/phase-7-plan.md` (Milestone plan)
- `docs/website-workspace.md` (Architecture, components, and user experience guide)
- `docs/frontend-api-integration.md` (API client, lifecycle, and network handling)
- `docs/tool-capability-availability.md` (Detailed breakdown of all 33 tools and availability)
- `docs/website-testing.md` (Test strategies and coverage)
- `docs/known-limitations.md` (Honest documentation of boundaries and technical limits)
- `docs/milestones/phase-7-report.md` (Final completion report)
