# Changelog

All notable changes to **Startup-PDF** are documented in this file.

## [Unreleased]

### Added
- **Office converters:** `word-to-pdf`, `powerpoint-to-pdf` and `excel-to-pdf` now render with an isolated headless LibreOffice, including images, charts, Unicode and the legacy `.doc`, `.ppt` and `.xls` formats. `pdf-to-word`, `pdf-to-powerpoint` and `pdf-to-excel` rebuild real paragraphs, headings, lists, tables and images. All six are marked `available` for online use.
- Excel to PDF options `sheets`, `fitColumnsToPage` and `showGridlines`.
- Conversion notes (for example, that OCR is needed) are shown on the website's result card.
- `office_to_pdf` engine status in `GET /api/v1/health` and the `SOFFICE_PATH` setting.

### Changed
- The Office tools accept exactly one file per job and refuse several instead of ignoring the extra ones.
- The backend image and CI install LibreOffice and metric-compatible fonts.

### Fixed
- Word, Excel and PowerPoint results could not be downloaded on the website, because every download was checked and named as a PDF.

### Security
- Office files with macros (including legacy formats), password protection or zip bombs are refused, and external references are removed before conversion.

## [0.1.0] — 2026-11-30 (Phase 14 Release Readiness Baseline)

### Added
- **Phase 1–7:** Foundation, canonical 33-tool catalog (`contracts/tool-catalog.json`), OpenAPI contracts (`contracts/openapi.yaml`), Flutter offline PDF engine (`DartPdfEngine`), FastAPI processing backend, and Next.js App Router workspace.
- **Phase 8–9:** Cross-platform parity, pure-Python format converters (`jpg-to-pdf`, `pdf-to-pdfa`, Office/HTML/Markdown conversion adapters with fidelity notices).
- **Phase 10:** OCR inspection & Tesseract adapter (`ocr-pdf`), structural PDF repair (`repair-pdf`), password encryption/unlock (`protect-pdf`, `unlock-pdf`), and irreversible redaction (`redact-pdf`).
- **Phase 11:** Content editing (`edit-pdf`), interactive AcroForm handling (`pdf-forms`), and document intelligence inspection.
- **Phase 12:** Visual & detached PKCS#7 digital signatures (`sign-pdf`), dual-document comparison (`compare-pdf`), and active-content security inspection.
- **Phase 13:** Multi-profile compression (`compress-pdf`), PDF/A-1b/2b/3b archival conversion & validation (`pdf-to-pdfa`), accessibility inspection & safe remediation, and optimization resource analysis.
- **Phase 14:** Output artifact download route (`GET /api/v1/files/{file_id}/download` and `/jobs/{id}/download` fallback), HTTP security headers middleware, liveness/readiness probes (`/health/live`, `/health/ready`), startup retention purge, CycloneDX 1.5 SBOM artifacts, production Docker/Compose templates, and E2E verification suite.
