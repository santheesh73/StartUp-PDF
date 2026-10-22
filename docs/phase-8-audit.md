# Startup-PDF — Phase 8 Repository & Capability Audit
## Cross-Platform Parity, Capability Reconciliation & Integration Audit

**Audit Date:** 2026-10-22  
**Auditor:** Principal Software Architect & QA Lead  
**Workspace:** `d:\Projects\Startup-PDF`  
**Git Branch:** `feat/phase-8-tool-parity` (branched from `main` at `b33bc75`)  

---

## 1. Executive Summary

This mandatory audit inspects the cross-platform capability landscape of Startup-PDF following the completion of Phases 1 through 7.
Startup-PDF encompasses three execution boundaries:
1. **Flutter Mobile Application (`mobile/`):** An offline-first mobile client. Phases 4 and 5 implemented and verified 13 core organization, editing, image conversion, compression, and scan tools running 100% locally on-device.
2. **FastAPI Backend (`backend/`):** A secure REST API providing file intake (`/api/v1/files/upload`), asynchronous job execution (`/api/v1/jobs`), 6-state lifecycle tracking, and verified binary delivery (`/api/v1/jobs/{job_id}/download`). As of Phase 6, `StandardPdfEngine` verified `rotate-pdf`.
3. **Next.js Web Application (`website/`):** A modern App Router web client with a public catalog (`/tools`), dynamic tool pages (`/tools/[toolId]`), and an interactive multi-tool workspace (`/workspace`) integrated with the Phase 6 backend.

The purpose of Phase 8 is to reconcile behavioral semantics, eliminate tool ID/indexing drift, standardize validation and error contracts, expand backend engine capability to achieve core parity with mobile, and formalize a cross-platform regression test suite.

---

## 2. Tool Implementation Inventory Across Platforms

### 2.1 The 33 Canonical Tools
All 33 tools are defined in `contracts/tool-catalog.json`.

| Category | Canonical IDs |
|---|---|
| **Organize PDF (5)** | `merge-pdf`, `split-pdf`, `remove-pages`, `extract-pages`, `organize-pages` |
| **Optimize PDF (2)** | `compress-pdf`, `repair-pdf` |
| **Convert to PDF (5)** | `jpg-to-pdf`, `word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`, `html-to-pdf` |
| **Convert from PDF (5)** | `pdf-to-jpg`, `pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel`, `pdf-to-markdown` |
| **Edit PDF (6)** | `rotate-pdf`, `page-numbers`, `watermark`, `crop-pdf`, `edit-pdf`, `pdf-forms` |
| **PDF Security (6)** | `unlock-pdf`, `protect-pdf`, `sign-pdf`, `redact-pdf`, `compare-pdf`, `pdf-to-pdfa` |
| **Scan & OCR (2)** | `scan-to-pdf`, `ocr-pdf` |
| **PDF Intelligence (2)** | `ai-summarizer`, `translate-pdf` |

### 2.2 Status by Execution Platform (Pre-Phase 8)

| Platform | Implemented & Verified Tools | Under Evaluation / Planned |
|---|---|---|
| **Flutter Mobile** | **13 Tools:** `merge-pdf`, `split-pdf`, `remove-pages`, `extract-pages`, `organize-pages`, `compress-pdf`, `jpg-to-pdf`, `pdf-to-jpg`, `rotate-pdf`, `page-numbers`, `watermark`, `crop-pdf`, `scan-to-pdf` | 20 Tools |
| **Online Backend** | **1 Tool:** `rotate-pdf` | 32 Tools |
| **Next.js Website** | **1 Online Tool:** `rotate-pdf` (plus capability-aware UI routing to mobile download or roadmap status for all 33) | 32 Tools |

---

## 3. Cross-Platform Semantic & Contract Inconsistencies

### 3.1 Page Numbering and Indexing Convention
- **Mobile (`mobile/lib/core/utilities/page_range_parser.dart`):** Uses 1-based indexing for user input and translates internally to 0-based indices for PDF object trees. Supports `"all"`, `"odd"`, `"even"`, single pages, contiguous ranges (`1-5`), and arbitrary permutations (`parsePermutation`).
- **Website (`website/lib/validation.ts`):** Parses comma-separated 1-based numbers and ranges (`1, 3-5, 8`), but previously lacked keywords like `"odd"` and `"even"` and semicolon delimiters.
- **Backend (`backend/app/engines/adapters/standard_engine.py`):** Expected either `"all"` or a pre-parsed JSON array of integers (`[1, 2, 3]`). It did not natively parse range strings like `"1-3, 5"` or `"odd"`.
- **Reconciliation Requirement:**
  1. Standardize user-facing indexing to strictly 1-based across all platforms.
  2. Align page range string parsers across Mobile, Web, and Backend to accept `"all"`, `"odd"`, `"even"`, comma/semicolon separators, and hyphenated ranges.

### 3.2 Rotation Semantics
- **Mobile (`mobile/lib/services/pdf/parser/pdf_document_manipulator.dart`):** Increments rotation modulo 360 clockwise. Accepts 90, 180, 270.
- **Website:** Accepts 90, 180, 270 clockwise.
- **Backend:** Increments rotation modulo 360 clockwise.
- **Status:** Semantics are already aligned at 90/180/270 clockwise modulo 360.

### 3.3 Backend Processing Engine Gaps (Core Organization Tools)
- Mobile has verified pure-local implementations for `organize-pages`, `remove-pages`, `extract-pages`, `merge-pdf`, and `split-pdf`.
- Backend `StandardPdfEngine` had only implemented `rotate-pdf`. Because `StandardPdfEngine` is an ISO 32000-1 pure-Python parser that can already resolve page indirect object IDs and manipulate dictionary keys, expanding it to support page extraction, page removal, and page organization will achieve core organization parity on the web!

### 3.4 File Validation Invariants
- **Mobile:** Validates PDF file header `%PDF-`, checks minimum length, verifies non-empty byte count.
- **Web Client:** Validates file size <= 50MB, `.pdf` extension, `application/pdf` MIME, and `%PDF-` signature.
- **Backend:** Enforces 50MB limit, `%PDF-` magic header, and `%%EOF` trailer.
- **Status:** Aligned at 50MB and ISO 32000-1 magic byte boundaries.

### 3.5 Filename Safety & Output Naming
- Mobile writes to a controlled app-private output directory (`LocalFilePipeline.defaultOutputDirectory`).
- Website sanitizes filenames from `Content-Disposition` headers, strips traversal sequences (`../`), and revokes `Blob` URLs promptly.
- Backend generates deterministic filenames based on UUID job IDs and sanitizes input names.

---

## 4. Parity Action Plan for Phase 8

1. **Reconcile Range Parsing:** Upgrade `website/lib/validation.ts` and `backend/app/engines/adapters/standard_engine.py` to match the comprehensive parser capabilities of Flutter mobile.
2. **Expand Backend Core Engine Support:** Implement `organize-pages`, `remove-pages`, and `extract-pages` directly in `StandardPdfEngine`, with strict ISO 32000-1 object re-indexing and output validation.
3. **Update Web Catalog & UI Workspace:** Reflect the new online capabilities in `website/lib/catalog.ts` and `website/components/workspace/`.
4. **Build Cross-Platform Regression Test Corpus:** Implement cross-engine parity tests in `website/tests/cross-platform-parity.test.ts`, `backend/tests/test_cross_platform_parity.py`, and `mobile/test/domain/cross_platform_parity_test.dart`.
5. **Update Canonical Capability Matrix:** Document exact availability across all 33 tools.
