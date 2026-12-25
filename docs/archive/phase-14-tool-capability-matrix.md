# Startup-PDF — Phase 14 Complete 33-Tool Capability Matrix

**Document ID:** MATRIX-PHASE-14-001  
**Source of Truth:** `contracts/tool-catalog.json` (33 canonical tools, 8 categories)  
**Date:** 2026-11-30

| # | Tool ID | Tool Name | Mobile UI | Mobile Processing | Website UI | Website Processing | Backend | Offline | Online | Tests | Limitations |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `merge-pdf` | Merge PDF | Implemented | Real (`DartPdfEngine`) | Implemented | Partial (backend gap) | Missing (`ENGINE_UNDER_EVALUATION`) | Yes | Partial | Partial | Mobile offline works; backend `StandardPdfEngine` lacks `merge-pdf`. |
| 2 | `split-pdf` | Split PDF | Implemented | Real (`DartPdfEngine`) | Implemented | Partial (backend gap) | Missing (`ENGINE_UNDER_EVALUATION`) | Yes | Partial | Partial | Mobile offline works; backend `StandardPdfEngine` lacks `split-pdf`. |
| 3 | `remove-pages` | Remove Pages | Implemented | Real (`DartPdfEngine`) | Implemented | Real (`StandardPdfEngine`) | Implemented | Yes | Yes | Verified | Full E2E verified on backend; pure-Dart on mobile. |
| 4 | `extract-pages` | Extract Pages | Implemented | Real (`DartPdfEngine`) | Implemented | Real (`StandardPdfEngine`) | Implemented | Yes | Yes | Verified | Full E2E verified on backend; pure-Dart on mobile. |
| 5 | `organize-pages` | Organize/Reorder Pages | Implemented | Real (`DartPdfEngine`) | Implemented | Real (`StandardPdfEngine`) | Implemented | Yes | Yes | Verified | Full E2E verified on backend; pure-Dart on mobile. |
| 6 | `compress-pdf` | Compress PDF | Implemented | Real (`PdfOptimizationService`) | Implemented | Real (`/optimization/compress`) | Implemented | Yes | Yes | Verified | 4 profiles; JPEG/Flate & orphan pruning; no JBIG2/font subsetting. |
| 7 | `repair-pdf` | Repair PDF | Missing | Missing | Implemented | Real (`StandardPdfEngine`) | Implemented | No | Yes | Verified | Backend-only structural xref/trailer repair; severe stream loss unrecoverable. |
| 8 | `jpg-to-pdf` | JPG to PDF | Implemented | Real (`DartPdfEngine`) | Implemented | Real (`ConversionManager`) | Implemented | Yes | Yes | Verified | Pure-Dart & pure-Python image embedding. |
| 9 | `word-to-pdf` | Word to PDF | Missing | Missing | Planned UI | Partial (`ConversionManager`) | Implemented (Pure Python) | No | Partial | Partial | Marked `planned` in catalog; pure-Python layout approximation vs LibreOffice. |
| 10 | `powerpoint-to-pdf` | PowerPoint to PDF | Missing | Missing | Planned UI | Partial (`ConversionManager`) | Implemented (Pure Python) | No | Partial | Partial | Marked `planned` in catalog; text/slide approximation without LibreOffice. |
| 11 | `excel-to-pdf` | Excel to PDF | Missing | Missing | Planned UI | Partial (`ConversionManager`) | Implemented (Pure Python) | No | Partial | Partial | Marked `planned` in catalog; tabular layout approximation. |
| 12 | `html-to-pdf` | HTML to PDF | Missing | Missing | Planned UI | Partial (`ConversionManager`) | Implemented (Pure Python) | No | Partial | Partial | Marked `planned` in catalog; basic HTML text layout without Chromium. |
| 13 | `pdf-to-jpg` | PDF to JPG | Implemented | Real (`DartPdfEngine`) | Implemented | Partial (backend gap) | Missing | Yes | No | Partial | Pure-Dart mobile export; backend lacks PDFium rasterizer. |
| 14 | `pdf-to-word` | PDF to Word | Missing | Missing | Planned UI | Partial (`ConversionManager`) | Implemented (Pure Python) | No | Partial | Partial | Marked `planned` in catalog; text/table DOCX export without scanned OCR. |
| 15 | `pdf-to-powerpoint` | PDF to PowerPoint | Missing | Missing | Planned UI | Partial (`ConversionManager`) | Implemented (Pure Python) | No | Partial | Partial | Marked `planned` in catalog; text-slide approximation. |
| 16 | `pdf-to-excel` | PDF to Excel | Missing | Missing | Planned UI | Partial (`ConversionManager`) | Implemented (Pure Python) | No | Partial | Partial | Marked `planned` in catalog; heuristic table extraction. |
| 17 | `pdf-to-markdown` | PDF to Markdown | Missing | Missing | Partial | Partial (`ConversionManager`) | Implemented | No | Partial | Partial | Marked `in_development` in catalog; emits OCR notice on scanned PDFs. |
| 18 | `rotate-pdf` | Rotate PDF | Implemented | Real (`DartPdfEngine`) | Implemented | Real (`StandardPdfEngine`) | Implemented | Yes | Yes | Verified | Full E2E verified across backend, website, and mobile. |
| 19 | `page-numbers` | Page Numbers | Implemented | Real (`DartPdfEngine`) | Implemented | Partial (backend gap) | Missing | Yes | No | Partial | Implemented offline on mobile; missing in backend `StandardPdfEngine`. |
| 20 | `watermark` | Watermark | Implemented | Real (`DartPdfEngine`) | Implemented | Partial (backend gap) | Missing | Yes | No | Partial | Implemented offline on mobile; missing in backend `StandardPdfEngine`. |
| 21 | `crop-pdf` | Crop PDF | Implemented | Real (`DartPdfEngine`) | Implemented | Partial (backend gap) | Missing | Yes | No | Partial | Implemented offline on mobile; missing in backend `StandardPdfEngine`. |
| 22 | `edit-pdf` | Edit PDF | Implemented | Real (`PdfEditingService`) | Implemented | Real (`/documents/edit`) | Implemented | Yes | Yes | Verified | Additive text, shapes, highlights; does not reflow existing text runs. |
| 23 | `pdf-forms` | PDF Forms | Implemented | Real (`PdfFormService`) | Implemented | Real (`/documents/forms/*`) | Implemented | Yes | Yes | Verified | AcroForm field inspection, filling, and flattening; no XFA support. |
| 24 | `unlock-pdf` | Unlock PDF | Missing | Missing | Implemented | Real (`StandardPdfEngine`) | Implemented | No | Yes | Verified | Supports RC4-128 / AES-128 / AES-256 with valid user/owner password. |
| 25 | `protect-pdf` | Protect PDF | Missing | Missing | Implemented | Real (`StandardPdfEngine`) | Implemented | No | Yes | Verified | Password encryption and ISO 32000-1 permissions bitmask enforcement. |
| 26 | `sign-pdf` | Sign PDF | Implemented | Real (`PdfSignatureService`) | Implemented | Real (`/signatures/sign`) | Implemented | Yes | Yes | Verified | Visual stamps on mobile & web; detached PKCS#7 CMS + X.509 on backend. |
| 27 | `redact-pdf` | Redact PDF | Missing | Missing | Implemented | Real (`StandardPdfEngine`) | Implemented | No | Yes | Verified | Irreversible content stream scrubbing; image-region pixelation not included. |
| 28 | `compare-pdf` | Compare PDF | Implemented | Real (`PdfComparisonService`) | Implemented | Real (`/documents/compare`) | Implemented | Yes | Yes | Verified | Text diff, geometry delta, and printable PDF report generation. |
| 29 | `pdf-to-pdfa` | Convert PDF to PDF/A | Implemented | Real (`PdfArchivalService`) | Implemented | Real (`/optimization/pdfa/*`) | Implemented | Yes | Yes | Verified | PDF/A-1b, 2b, 3b OutputIntents + XMP injection & clause validation. |
| 30 | `scan-to-pdf` | Scan to PDF | Implemented | Real (`DartPdfEngine`) | Implemented | Real (`StandardPdfEngine`) | Implemented | Yes | Yes | Verified | Image capture/embed to multi-page PDF. |
| 31 | `ocr-pdf` | OCR PDF | Missing | Missing | Implemented | Real (`OcrEngineAdapter`) | Implemented | No | Yes | Verified | Inspection works everywhere; full text recognition requires host `tesseract`. |
| 32 | `ai-summarizer` | AI Summarizer | Missing | Missing | Planned UI | Missing | Missing | No | No | Missing | Explicitly `planned` in catalog; no LLM provider keys or fake output. |
| 33 | `translate-pdf` | Translate PDF | Missing | Missing | Planned UI | Missing | Missing | No | No | Missing | Explicitly `planned` in catalog; no LLM provider keys or fake output. |
