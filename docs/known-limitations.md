# Startup-PDF — Technical Boundaries & Known Limitations
## Phase 8 Architectural & Operational Disclosure

**Document ID:** DOC-LIM-001  
**Project:** Startup-PDF  
**Subsystem:** Cross-Platform (Website, Backend, Mobile)  
**Date:** 2026-10-22  

---

## 1. Purpose

In adherence to Startup-PDF's core engineering principle of transparent capability reporting, this document explicitly outlines the technical limits, operational boundaries, and planned capabilities of the platform as of Phase 8.

---

## 2. Processing Engine Capabilities

### 2.1 Online Backend (`backend/`)
- **Active Engine:** `StandardPdfEngine` (ISO 32000-1 pure Python).
- **Verified Operations (4 Tools):**
  1. `rotate-pdf`: Rotates all pages or custom page subsets (90°, 180°, 270° clockwise) with cumulative modulo 360 calculation.
  2. `organize-pages`: Re-indexes page order based on a validated 1-based permutation sequence.
  3. `remove-pages`: Removes specified page subsets (with safeguard preventing removal of all pages).
  4. `extract-pages`: Extracts specified pages into a new valid ISO 32000-1 document.
- **Other 29 Catalog Tools:** The backend accepts jobs for all canonical tools, but returns an explicit `ENGINE_UNDER_EVALUATION` status for unverified operations rather than producing mock or unverified outputs.

### 2.2 Mobile Application (`mobile/`)
- **Active Engine:** `DartPdfEngine` with native bindings and permissive PDF parsing.
- **Offline Operations (13 Tools):**
  1. `merge-pdf`
  2. `split-pdf`
  3. `remove-pages`
  4. `extract-pages`
  5. `organize-pages`
  6. `compress-pdf`
  7. `jpg-to-pdf`
  8. `pdf-to-jpg`
  9. `rotate-pdf`
  10. `page-numbers`
  11. `watermark`
  12. `crop-pdf`
  13. `scan-to-pdf`
- **Network Independence:** Mobile tools execute 100% locally on device with zero network calls, zero analytics, and zero cloud fallback.

### 2.3 Planned Tools (20 Tools)
The remaining 20 tools (such as Office document conversions, full OCR, PDF form filling, digital signatures, and PDF/A conversion) are cataloged in `contracts/tool-catalog.json` with strict schemas, but are marked `planned` pending candidate engine evaluation (LibreOffice, Tesseract, PDFium/MuPDF).

---

## 3. Storage & Resource Limits

| Parameter | Limit | Enforcement Location |
|---|---|---|
| **Max Upload File Size** | 50MB (`MAX_UPLOAD_SIZE_BYTES`) | Client (`website/lib/validation.ts`) and Server (`backend/app/core/config.py`) |
| **Allowed File Format** | PDF (`application/pdf`, `.pdf`) | Client extension/MIME check and Server `%PDF-` magic byte inspection |
| **Retention Duration** | 60 minutes (`FILE_RETENTION_MINUTES`) | Background cleanup thread (`backend/app/storage/local.py`) |
| **Job Timeout** | 5 minutes | Backend task runner (`backend/app/services/job_service.py`) |
| **Status Polling Limit** | 60 attempts (~2–3 minutes with backoff) | Frontend client (`website/lib/api/client.ts`) |

---

## 4. Architectural Boundaries

- **Single-Node Storage:** Phase 6/8 backend uses bounded local filesystem storage (`storage/uploads/` and `storage/outputs/`). Redis, Celery, and S3-compatible object storage are planned for distributed enterprise deployment in subsequent phases.
- **Memory Consumption:** The pure-Python PDF parser loads file cross-reference structures into memory. Extremely large documents (>200MB or >1000 pages) may require streaming parser enhancements in Phase 9+.
- **Browser File Storage:** The website does not store PDF documents in `localStorage` or `IndexedDB`, ensuring user documents are never left behind in the client browser. Temporary `Blob` URLs are revoked within 1000ms after download.
