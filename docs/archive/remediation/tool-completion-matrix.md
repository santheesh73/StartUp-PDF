# Startup-PDF — Pre-Phase 15 Complete 33-Tool Completion Matrix

**Source of Truth:** `contracts/tool-catalog.json` (33 tools, 8 categories)  
**Date:** 2026-11-30

| # | Tool ID | Catalog Status | Backend | Website | Mobile (Offline) | Notes / Limitations |
|---|---|---|---|---|---|---|
| 1 | `merge-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Multi-PDF merge with object ID remapping; verified E2E. |
| 2 | `split-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Page range extraction; verified E2E. |
| 3 | `remove-pages` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Verified E2E. |
| 4 | `extract-pages` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Verified E2E. |
| 5 | `organize-pages` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Verified E2E. |
| 6 | `compress-pdf` | `available` | Implemented (`PdfCompressionEngine`) | Implemented | Real (`PdfOptimizationService`) | 4 profiles; JPEG/Flate & orphan pruning. |
| 7 | `repair-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Missing (online-only) | Xref/trailer repair; severe stream loss unrecoverable. |
| 8 | `jpg-to-pdf` | `available` | Implemented (`ConversionManager`) | Implemented | Real (`DartPdfEngine`) | Image-to-PDF embedding. |
| 9 | `word-to-pdf` | `planned` | Pure-Python (`ConversionManager`) | Planned UI | Missing | Lacks host LibreOffice (`soffice`) for complex DOCX fidelity. |
| 10 | `powerpoint-to-pdf` | `planned` | Pure-Python (`ConversionManager`) | Planned UI | Missing | Lacks host LibreOffice for slide rendering fidelity. |
| 11 | `excel-to-pdf` | `planned` | Pure-Python (`ConversionManager`) | Planned UI | Missing | Lacks host LibreOffice for spreadsheet print layout. |
| 12 | `html-to-pdf` | `planned` | Pure-Python (`ConversionManager`) | Planned UI | Missing | SSRF-guarded parser; lacks Chromium CSS layout engine. |
| 13 | `pdf-to-jpg` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Pure-Python Pillow text/layout rasterization (host PDFium absent). |
| 14 | `pdf-to-word` | `planned` | Pure-Python (`ConversionManager`) | Planned UI | Missing | Text/table DOCX extraction; no scanned OCR. |
| 15 | `pdf-to-powerpoint` | `planned` | Pure-Python (`ConversionManager`) | Planned UI | Missing | Basic text slide export. |
| 16 | `pdf-to-excel` | `planned` | Pure-Python (`ConversionManager`) | Planned UI | Missing | Heuristic table extraction. |
| 17 | `pdf-to-markdown` | `in_development` | Pure-Python (`ConversionManager`) | Partial | Missing | Emits OCR notice on scanned PDFs. |
| 18 | `rotate-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Verified E2E across platforms. |
| 19 | `page-numbers` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Helvetica page number stamping; verified E2E. |
| 20 | `watermark` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Text watermark with opacity & rotation; verified E2E. |
| 21 | `crop-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | `/CropBox` geometry update; verified E2E. |
| 22 | `edit-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`PdfEditingService`) | Additive text/shapes/highlights. |
| 23 | `pdf-forms` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`PdfFormService`) | AcroForm inspect/fill/flatten (no XFA). |
| 24 | `unlock-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Missing (online-only) | RC4-128 / AES-128 / AES-256 decryption. |
| 25 | `protect-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Missing (online-only) | Password & `/P` permissions encryption. |
| 26 | `sign-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`PdfSignatureService`) | Visual stamps + detached PKCS#7 CMS on backend. |
| 27 | `redact-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Missing (online-only) | Content stream text scrubbing. |
| 28 | `compare-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`PdfComparisonService`) | Text diff, geometry delta, PDF report. |
| 29 | `pdf-to-pdfa` | `available` | Implemented (`PdfArchivalEngine`) | Implemented | Real (`PdfArchivalService`) | PDF/A-1b, 2b, 3b; lacks external `veraPDF` binary. |
| 30 | `scan-to-pdf` | `available` | Implemented (`StandardPdfEngine`) | Implemented | Real (`DartPdfEngine`) | Image capture/embed. |
| 31 | `ocr-pdf` | `available` | Implemented (`OcrEngineAdapter`) | Implemented | Missing (online-only) | Inspection works; full OCR requires host `tesseract`. |
| 32 | `ai-summarizer` | `planned` | Provider abstraction (`/ai/summarize`) | Planned UI | Missing | Blocked by missing `AI_API_KEY`; returns honest `503` when unconfigured. |
| 33 | `translate-pdf` | `planned` | Provider abstraction (`/ai/translate`) | Planned UI | Missing | Blocked by missing `AI_API_KEY`; returns honest `503` when unconfigured. |
