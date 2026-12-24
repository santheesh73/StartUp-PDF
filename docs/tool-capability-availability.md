# Startup-PDF — Tool Capability & Availability Matrix
## Phase 7 Canonical Inventory Status

**Document ID:** DOC-CAP-003  
**Project:** Startup-PDF  
**Reference:** `contracts/tool-catalog.json` & `contracts/openapi.yaml`  
**Date:** 2026-10-22  

---

## 1. Availability Principles

Startup-PDF enforces absolute honesty regarding tool availability across execution boundaries.
No feature is advertised as functional online unless it is verified against a real processing engine.

The canonical catalog defines 33 tools across 8 categories:

### Status Categories
1. **Online Verified (`online_verified`):** Implemented and verified end-to-end in the backend engine (`StandardPdfEngine`).
2. **Mobile Offline Available (`mobile_offline`):** Implemented and verified for 100% offline on-device processing in the Flutter mobile application (Phases 4 & 5). Online backend server engine is under evaluation.
3. **Planned Roadmap (`planned`):** Formally cataloged in the canonical specification with schema and acceptance criteria. Engines are under technical evaluation.

---

## 2. Complete 33-Tool Inventory & Capability Status

| # | Tool ID | Tool Name | Category | Status in Phase 7 | Online Execution | Mobile Offline Execution |
|---|---|---|---|---|---|---|
| 1 | `merge-pdf` | Merge PDF | Organize | `mobile_offline` | Under Evaluation | **Verified (Phase 4)** |
| 2 | `split-pdf` | Split PDF | Organize | `mobile_offline` | Under Evaluation | **Verified (Phase 4)** |
| 3 | `remove-pages` | Remove Pages | Organize | `mobile_offline` | Under Evaluation | **Verified (Phase 4)** |
| 4 | `extract-pages` | Extract Pages | Organize | `mobile_offline` | Under Evaluation | **Verified (Phase 4)** |
| 5 | `organize-pages` | Organize/Reorder Pages | Organize | `mobile_offline` | Under Evaluation | **Verified (Phase 4)** |
| 6 | `compress-pdf` | Compress PDF | Optimize | `mobile_offline` | Under Evaluation | **Verified (Phase 5)** |
| 7 | `repair-pdf` | Repair PDF | Optimize | `planned` | Planned | Planned |
| 8 | `jpg-to-pdf` | JPG to PDF | Convert to PDF | `mobile_offline` | Under Evaluation | **Verified (Phase 5)** |
| 9 | `word-to-pdf` | Word to PDF | Convert to PDF | **`online_verified`** | **Verified (Office converters)** | Cloud Only |
| 10 | `powerpoint-to-pdf` | PowerPoint to PDF | Convert to PDF | **`online_verified`** | **Verified (Office converters)** | Cloud Only |
| 11 | `excel-to-pdf` | Excel to PDF | Convert to PDF | **`online_verified`** | **Verified (Office converters)** | Cloud Only |
| 12 | `html-to-pdf` | HTML to PDF | Convert to PDF | `planned` | Planned (Server Only) | Under Investigation |
| 13 | `pdf-to-jpg` | PDF to JPG | Convert from PDF | `mobile_offline` | Under Evaluation | **Verified (Phase 5)** |
| 14 | `pdf-to-word` | PDF to Word | Convert from PDF | **`online_verified`** | **Verified (Office converters)** | Cloud Only |
| 15 | `pdf-to-powerpoint` | PDF to PowerPoint | Convert from PDF | **`online_verified`** | **Verified (Office converters)** | Cloud Only |
| 16 | `pdf-to-excel` | PDF to Excel | Convert from PDF | **`online_verified`** | **Verified (Office converters)** | Cloud Only |
| 17 | `pdf-to-markdown` | PDF to Markdown | Convert from PDF | `planned` | Under Evaluation | Planned |
| 18 | `rotate-pdf` | Rotate PDF | Edit | **`online_verified`** | **Verified (Phase 6)** | **Verified (Phase 5)** |
| 19 | `page-numbers` | Page Numbers | Edit | `mobile_offline` | Under Evaluation | **Verified (Phase 5)** |
| 20 | `watermark` | Watermark | Edit | `mobile_offline` | Under Evaluation | **Verified (Phase 5)** |
| 21 | `crop-pdf` | Crop PDF | Edit | `mobile_offline` | Under Evaluation | **Verified (Phase 5)** |
| 22 | `edit-pdf` | Edit PDF | Edit | `planned` | Planned | Planned |
| 23 | `pdf-forms` | PDF Forms | Edit | `planned` | Planned | Planned |
| 24 | `unlock-pdf` | Unlock PDF | Security | `planned` | Under Evaluation | Planned |
| 25 | `protect-pdf` | Protect PDF | Security | `planned` | Under Evaluation | Planned |
| 26 | `sign-pdf` | Sign PDF | Security | `planned` | Under Evaluation | Planned |
| 27 | `redact-pdf` | Redact PDF | Security | `planned` | Under Evaluation | Planned |
| 28 | `compare-pdf` | Compare PDF | Security | `planned` | Planned | Planned |
| 29 | `pdf-to-pdfa` | Convert PDF to PDF/A | Security | `planned` | Planned | Planned |
| 30 | `scan-to-pdf` | Scan to PDF | Scan | `mobile_offline` | Under Evaluation | **Verified (Phase 5)** |
| 31 | `ocr-pdf` | OCR PDF | Scan | `planned` | Under Evaluation | Planned |
| 32 | `ai-summarizer` | AI Summarizer | AI | `planned` | Planned | Planned |
| 33 | `translate-pdf` | Translate PDF | AI | `planned` | Planned | Planned |

---

## 3. Summary Counts

- **Total Canonical Tools:** 33
- **Online Verified Tools:** 7 (`rotate-pdf`, `word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`, `pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel`)
- **Mobile Offline Verified Tools:** 13
- **Planned Roadmap Tools:** 14
