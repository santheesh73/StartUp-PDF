# Independent Audit 7 — PDF Quality, Standards & Conversions

**Audit Date:** 2026-12-01

## 1. Real Output Verification
- **Page & Geometry Tools:** `merge-pdf`, `split-pdf`, `remove-pages`, `extract-pages`, `organize-pages`, `rotate-pdf`, `page-numbers`, `watermark`, `crop-pdf` produce valid ISO 32000-1 PDFs with verified page counts, rotations, and `/CropBox` entries.
- **Security Tools:** `protect-pdf` / `unlock-pdf` (RC4/AES), `redact-pdf` (content stream scrubbing; does not pixelate embedded raster images), `sign-pdf` (visual + detached PKCS#7 CMS `/ByteRange`), `compare-pdf` (text diff + PDF report).
- **PDF/A (`pdf-to-pdfa`):** Injects `/OutputIntents` (`/GTS_PDFA1..3`) and XMP `pdfaid:part` metadata and runs internal clause checks (`PdfAValidator`). **Distinction:** Internal clause checks are **not** full ISO 19005 certification; external `veraPDF` is absent on this host.
- **Accessibility:** Heuristic AST checks only; does not prove WCAG 2.1 AA or PDF/UA-1 compliance.
- **Office/HTML & JPG Rasterization:** Pure-Python approximations without host LibreOffice, Chromium, or PDFium; accurately kept `planned` for Office/HTML.
