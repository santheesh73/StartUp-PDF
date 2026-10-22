# Startup-PDF — Online PDF Workspace Architecture & User Guide
## Phase 7 Frontend Implementation

**Document ID:** DOC-WS-001  
**Project:** Startup-PDF  
**Subsystem:** Next.js Web Application (`website/`)  
**Date:** 2026-10-22  

---

## 1. Overview & Purpose

The Startup-PDF Online Workspace provides a confidential, contract-validated web interface for document transformations. While our mobile application operates 100% offline, the web workspace allows desktop and browser users to process PDF files through our secure, asynchronous backend engine with full transparency and zero hidden telemetry.

---

## 2. Route Architecture

The website application routes are organized as follows:

| Route | Purpose | Key Components |
|---|---|---|
| `/` | Landing page explaining privacy principles, mobile app, and online workspace | `HomePage` |
| `/tools` | Searchable, capability-aware catalog of all 33 canonical PDF tools | `ToolsCatalogPage`, `Search`, filter pills |
| `/tools/[toolId]` | Dynamic individual tool page (focused workspace for online tools, roadmap & mobile guidance for others) | `ToolPage`, `WorkspaceView`, `ToolHeader` |
| `/workspace` | Central interactive multi-tool workspace with live tool switcher | `WorkspaceView`, `FileSelector`, `RotateSettings`, `JobLifecycleTracker`, `JobResultCard` |
| `/features` | Static inventory of all 33 tools across 8 categories | `FeaturesPage` |
| `/download` | Mobile application download and installation guidance | `DownloadPage` |
| `/privacy` | Data retention policy, encryption details, and confidentiality model | `PrivacyPage` |

---

## 3. The 5-Stage Interactive Processing Experience

When executing operations in `/workspace` or `/tools/rotate-pdf`:

### Stage 1: Document Intake & Client Validation (`FileSelector`)
- Native drag-and-drop or file picker.
- Client-side validation:
  - Enforces 50MB maximum file size (`MAX_UPLOAD_SIZE_BYTES`), matching backend limits.
  - Rejects empty 0-byte files.
  - Verifies `.pdf` extension and `application/pdf` MIME type.
- Selected file descriptor shows filename, formatted size (KB/MB), and removal action.

### Stage 2: Operation Parameter Configuration (`RotateSettings`)
- **Rotation Angle:** 90° Clockwise, 180° Half turn, 270° Counter-Clockwise.
- **Target Page Selection:**
  - "All pages" (default).
  - "Selective pages / ranges" with syntax validation for single pages and ranges (e.g. `1, 3-5, 8`).

### Stage 3: Preflight Review & Dispatch (`PreflightReview`)
- Summarizes document name, file size, target angle, and page ranges.
- Displays privacy disclosure: files are processed in isolated sandbox memory and purged within 60 minutes.
- Submits file to `POST /api/v1/files/upload` and enqueues job via `POST /api/v1/jobs`.

### Stage 4: Live Asynchronous Job Tracking (`JobLifecycleTracker`)
- Subscribes to status updates via exponential backoff polling (`pollJobStatus()`).
- Shows state badges: `queued` (amber), `processing` (blue), `failed` (red), `cancelled` (gray), `expired` (amber).
- Real progress percentage indicator from backend (`progressPercent`).
- Cooperative cancellation: User can click "Cancel Operation", which calls `POST /api/v1/jobs/{job_id}/cancel`.
- Displays structured error details (`code`, `message`, `correlationId`) on failure.

### Stage 5: Verified Output & Download (`JobResultCard`)
- Rendered only upon confirmed `succeeded` status.
- Displays output filename, size, format verification, and retention countdown.
- "Download Processed PDF" button:
  - Fetches binary stream from `GET /api/v1/jobs/{job_id}/download`.
  - Performs client-side invariant verification by checking the `%PDF-` signature magic bytes.
  - Triggers browser file download using sanitized filename.
  - Revokes object URL promptly to prevent browser memory leaks.
- "Process Another Document" button to reset workspace state.

---

## 4. Accessibility & UI Quality (WCAG 2.2 AA)

- **Semantic Elements:** Standard `<button>`, `<input>`, `<select>`, `<label>`, and `<header>` tags.
- **Screen Reader Support:** Live regions (`role="status"`, `aria-live="polite"`) announce job state transitions.
- **Keyboard Navigation:** Full focus ring visibility, Enter/Space activation on drop zones, and accessible radio groups.
- **Color Contrast:** Neutral dark/light zinc color palettes with 4.5:1 minimum contrast ratios for body text and 3:1 for interactive controls.
- **Responsive Design:** Fluid layout across mobile (<640px), tablet (640-1024px), and desktop (>1024px) viewports.
