# AUD-06 — Tool Catalog & External Dependency Readiness Report

**Date:** 2026-12-04  
**Source of Truth:** `contracts/tool-catalog.json` (33 canonical tools, 8 categories)

## Status Breakdown
- **23 `available` tools:** All 23 have real backend implementations (`StandardPdfEngine` = 20, `ConversionManager` = `jpg-to-pdf` + `pdf-to-pdfa`, `PdfCompressionEngine` = `compress-pdf`); 18 run offline in Mobile `DartPdfEngine`.
- **1 `in_development` tool (`pdf-to-markdown`):** Pure-Python backend text/table extraction; emits OCR warning on scanned PDFs.
- **9 `planned` tools (kept `planned` honestly):**
  - 7 Office/HTML converters (`word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`, `html-to-pdf`, `pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel`): pure-Python layout approximations exist; full fidelity requires host LibreOffice (`soffice`, MPL-2.0) or Chromium (BSD-3-Clause).
  - 2 AI tools (`ai-summarizer`, `translate-pdf`): provider abstraction (`/api/v1/ai/*`) enforces `userConsent=true` (`400`) and returns `503 AI_PROVIDER_UNAVAILABLE` without hardcoded keys when `AI_API_KEY` is unset.
- **Optional Host Binaries:** `tesseract` (Apache-2.0, full OCR), `verapdf` (GPLv3/MPLv2 CLI decoupled, external ISO 19005 certification), and `PDFium` (Apache-2.0/BSD-3-Clause, full vector rasterization) are absent on this host.
