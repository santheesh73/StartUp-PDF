# Startup-PDF — Cross-Platform Capability & Parity Matrix
## Phase 8 Canonical Execution Specification

**Document ID:** DOC-MAT-008  
**Project:** Startup-PDF  
**Reference:** `contracts/tool-catalog.json`  
**Date:** 2026-10-22  
**Status Definitions:**
- **`verified`:** Implemented and validated with real automated end-to-end/integration tests against actual PDF fixtures.
- **`implemented_unverified`:** Code exists but lacks complete automated test coverage or output validation.
- **`planned`:** Formally cataloged in product specifications with schemas and acceptance criteria; candidate engines under evaluation.
- **`unavailable`:** Explicitly not supported on this platform due to platform security or architectural constraints.

---

## 1. Complete 33-Tool Cross-Platform Matrix

| # | Tool ID | Tool Name | Category | Mobile Availability | Mobile Mode | Website Availability | Website Mode | Backend Availability | Offline Ready |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `merge-pdf` | Merge PDF | Organize | **`verified`** | `local` | `planned` | `online` | `under_evaluation` | Yes (Mobile) |
| 2 | `split-pdf` | Split PDF | Organize | **`verified`** | `local` | `planned` | `online` | `under_evaluation` | Yes (Mobile) |
| 3 | `remove-pages` | Remove Pages | Organize | **`verified`** | `local` | **`verified`** | `online` | **`verified`** | Yes (Mobile) |
| 4 | `extract-pages` | Extract Pages | Organize | **`verified`** | `local` | **`verified`** | `online` | **`verified`** | Yes (Mobile) |
| 5 | `organize-pages` | Organize/Reorder Pages | Organize | **`verified`** | `local` | **`verified`** | `online` | **`verified`** | Yes (Mobile) |
| 6 | `compress-pdf` | Compress PDF | Optimize | **`verified`** | `local` | `planned` | `online` | `under_evaluation` | Yes (Mobile) |
| 7 | `repair-pdf` | Repair PDF | Optimize | `planned` | `local` | `planned` | `online` | `under_evaluation` | Under Eval |
| 8 | `jpg-to-pdf` | JPG to PDF | Convert to PDF | **`verified`** | `local` | `planned` | `online` | `under_evaluation` | Yes (Mobile) |
| 9 | `word-to-pdf` | Word to PDF | Convert to PDF | `unavailable` | N/A | **`verified`** | `online` | **`verified`** | No (Cloud Only) |
| 10 | `powerpoint-to-pdf` | PowerPoint to PDF | Convert to PDF | `unavailable` | N/A | **`verified`** | `online` | **`verified`** | No (Cloud Only) |
| 11 | `excel-to-pdf` | Excel to PDF | Convert to PDF | `unavailable` | N/A | **`verified`** | `online` | **`verified`** | No (Cloud Only) |
| 12 | `html-to-pdf` | HTML to PDF | Convert to PDF | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 13 | `pdf-to-jpg` | PDF to JPG | Convert from PDF | **`verified`** | `local` | `planned` | `online` | `under_evaluation` | Yes (Mobile) |
| 14 | `pdf-to-word` | PDF to Word | Convert from PDF | `unavailable` | N/A | **`verified`** | `online` | **`verified`** | No (Cloud Only) |
| 15 | `pdf-to-powerpoint` | PDF to PowerPoint | Convert from PDF | `unavailable` | N/A | **`verified`** | `online` | **`verified`** | No (Cloud Only) |
| 16 | `pdf-to-excel` | PDF to Excel | Convert from PDF | `unavailable` | N/A | **`verified`** | `online` | **`verified`** | No (Cloud Only) |
| 17 | `pdf-to-markdown` | PDF to Markdown | Convert from PDF | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 18 | `rotate-pdf` | Rotate PDF | Edit | **`verified`** | `local` | **`verified`** | `online` | **`verified`** | Yes (Mobile) |
| 19 | `page-numbers` | Page Numbers | Edit | **`verified`** | `local` | `planned` | `online` | `under_evaluation` | Yes (Mobile) |
| 20 | `watermark` | Watermark | Edit | **`verified`** | `local` | `planned` | `online` | `under_evaluation` | Yes (Mobile) |
| 21 | `crop-pdf` | Crop PDF | Edit | **`verified`** | `local` | `planned` | `online` | `under_evaluation` | Yes (Mobile) |
| 22 | `edit-pdf` | Edit PDF | Edit | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 23 | `pdf-forms` | PDF Forms | Edit | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 24 | `unlock-pdf` | Unlock PDF | Security | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 25 | `protect-pdf` | Protect PDF | Security | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 26 | `sign-pdf` | Sign PDF | Security | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 27 | `redact-pdf` | Redact PDF | Security | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 28 | `compare-pdf` | Compare PDF | Security | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 29 | `pdf-to-pdfa` | Convert PDF to PDF/A | Security | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 30 | `scan-to-pdf` | Scan to PDF | Scan | **`verified`** | `local` | `unavailable` | N/A | `unavailable` | Yes (Device Cam) |
| 31 | `ocr-pdf` | OCR PDF | Scan | `planned` | `local` | `planned` | `online` | `planned` | Under Eval |
| 32 | `ai-summarizer` | AI Summarizer | AI | `planned` | `hybrid` | `planned` | `online` | `planned` | Opt-in Cloud |
| 33 | `translate-pdf` | Translate PDF | AI | `planned` | `hybrid` | `planned` | `online` | `planned` | Opt-in Cloud |

---

## 2. Statistical Breakdown

- **Total Canonical Tools:** 33
- **Verified Mobile Tools:** 13 (all 100% offline-first)
- **Verified Backend Tools:** 10 (`rotate-pdf`, `organize-pages`, `remove-pages`, `extract-pages`, `word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`, `pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel`)
- **Verified Website Tools:** 10 (`rotate-pdf`, `organize-pages`, `remove-pages`, `extract-pages`, `word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`, `pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel`)
- **Dual-Platform Verified Tools (Both Mobile & Web):** 4
- **Planned / Under Evaluation Tools:** 14
- **Platform-Exclusive Tools:**
  - `scan-to-pdf` is mobile-exclusive due to physical camera and document edge sensor requirements.
  - Office conversions (`word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`, `pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel`) are server-only due to headless document engine dependencies.
