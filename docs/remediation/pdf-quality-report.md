# Startup-PDF — PDF Conversion Quality & Validation Report

**Date:** 2026-11-30

## 1. Real Output Validation
- **6 New Backend Handlers:** `merge-pdf` (page count 2+3=5 verified), `split-pdf` (range 1-2=2p verified), `page-numbers` (`Page 1 of 2` stamped), `watermark` (`CONFIDENTIAL` with `/ExtGState` opacity & rotation), `crop-pdf` (`/CropBox` updated), `pdf-to-jpg` (genuine JPEG `\xff\xd8\xff` rendered via Pillow).
- **PDF/A (`pdf-to-pdfa`):** Generates PDF/A-1b, 2b, 3b OutputIntents & XMP metadata, validated by internal clause checks. **Honest Limitation:** External `veraPDF` binary is not installed on this host, so independent third-party ISO 19005 certification was not executed.
- **Accessibility:** Heuristic AST checks only; explicitly disclaimed as not constituting legal WCAG 2.1 AA / PDF/UA certification.
- **Office & HTML Conversions:** Pure-Python converters in `ConversionManager` are functional with macro/SSRF protections, but remain `planned` in `tool-catalog.json` due to layout fidelity limits without host LibreOffice (`soffice`) or Chromium.
- **OCR (`ocr-pdf`):** Inspection works; full OCR text recognition requires host `tesseract` (not installed on host).
