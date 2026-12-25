# Independent Audit 2 — 33-Tool Implementation Verification

**Audit Date:** 2026-12-01  
**Source of Truth:** `contracts/tool-catalog.json` (33 tools, 8 categories)

## 1. Verification Summary
- **23 `available` tools:**
  - `StandardPdfEngine.SUPPORTED_TOOLS` (`backend/app/engines/adapters/standard_engine.py`) genuinely dispatches 20 tools (`merge-pdf`, `split-pdf`, `rotate-pdf`, `organize-pages`, `remove-pages`, `extract-pages`, `page-numbers`, `watermark`, `crop-pdf`, `pdf-to-jpg`, `repair-pdf`, `unlock-pdf`, `protect-pdf`, `redact-pdf`, `ocr-pdf`, `scan-to-pdf`, `edit-pdf`, `pdf-forms`, `sign-pdf`, `compare-pdf`).
  - `ConversionManager` handles `jpg-to-pdf` and `pdf-to-pdfa`; `PdfCompressionEngine` handles `compress-pdf` (via `/api/v1/optimization/compress`).
  - Mobile `DartPdfEngine` (`mobile/lib/services/pdf/adapters/dart_pdf_engine.dart`) supports 18 canonical tools offline (`merge-pdf`, `split-pdf`, `extract-pages`, `remove-pages`, `rotate-pdf`, `organize-pages`, `page-numbers`, `watermark`, `crop-pdf`, `jpg-to-pdf`, `pdf-to-jpg`, `compress-pdf`, `scan-to-pdf`, `edit-pdf`, `pdf-forms`, `sign-pdf`, `compare-pdf`, `pdf-to-pdfa`). `repair-pdf`, `unlock-pdf`, `protect-pdf`, `redact-pdf`, and `ocr-pdf` remain online/backend-only.
- **1 `in_development` tool (`pdf-to-markdown`):** Pure-Python text/table extraction in `ConversionManager`; emits OCR notice for scanned PDFs.
- **9 `planned` tools:**
  - 7 Office/HTML converters (`word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`, `html-to-pdf`, `pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel`): pure-Python approximations exist in `ConversionManager`, accurately kept `planned` because host LibreOffice (`soffice`) and Chromium are unavailable.
  - 2 AI tools (`ai-summarizer`, `translate-pdf`): provider abstraction implemented (`/api/v1/ai/*`); kept `planned` and returns `503 AI_PROVIDER_UNAVAILABLE` when `AI_API_KEY` is unset.

## 2. Technical Limitations Observed
- `pdf-to-jpg` on backend renders extracted text via Pillow onto a white canvas rather than full vector/font PDFium rasterization.
- `ocr-pdf` performs document inspection in pure Python, but full OCR text recognition requires host `tesseract` (absent on current host).
