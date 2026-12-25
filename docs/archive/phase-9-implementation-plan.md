# Startup-PDF — Phase 9 Master Implementation Plan
## Advanced Document Conversion, Format Fidelity & Output Validation

**Document ID:** DOC-PLAN-009  
**Project:** Startup-PDF  
**Reference:** `<original_task>` Master Implementation Prompt  
**Date:** 2026-10-22  
**Status:** APPROVED FOR EXECUTION  

---

## 1. Objectives & Scope

Phase 9 establishes production-grade document conversion services, format fidelity models, output validators, and cross-platform capability reporting for Startup-PDF.

### Primary Conversion Tools in Scope:
1. `jpg-to-pdf`: Convert JPEG and PNG images to standardized ISO 32000-1 PDF (Backend & Mobile audit).
2. `word-to-pdf`: Convert Microsoft Word `.docx` documents to formatted PDF with paragraphs, headings, tables, and page layout.
3. `powerpoint-to-pdf`: Convert Microsoft PowerPoint `.pptx` slides to landscape PDF pages matching slide aspect ratio (16:9).
4. `excel-to-pdf`: Convert Microsoft Excel `.xlsx` spreadsheets to printable PDF reports with gridlines, headers, and pagination.
5. `html-to-pdf`: Secure HTML-to-PDF compilation with strict SSRF defense, JavaScript stripping, and print CSS layout.
6. `pdf-to-word`: Extract text, headings, and tabular structures from PDF into editable ECMA-376 `.docx` files.
7. `pdf-to-excel`: Extract structured tables and numerical data grids from PDF into valid `.xlsx` spreadsheets.
8. `pdf-to-powerpoint`: Reconstruct PDF pages into `.pptx` presentation slides.
9. `pdf-to-markdown`: Extract headings, paragraphs, lists, and tables into clean CommonMark Markdown with scanned OCR detection.
10. `pdf-to-pdfa`: Convert standard PDF to ISO 19005-1 PDF/A-1b with embedded OutputIntent, sRGB color conditions, XMP metadata, and validation.

---

## 2. Technical Architecture & Component Design

### 2.1 Backend Conversion Subsystem (`backend/app/engines/conversion/`)
- `base.py`:
  - `ConversionResult`: data class holding `output_path`, `output_format`, `page_count`, `warnings: list[str]`, `metadata: dict[str, Any]`, `fidelity_capabilities: list[str]`.
  - `BaseConverter`: abstract contract requiring `can_convert()`, `validate_input()`, `convert()`, `validate_output()`.
- Format Converters:
  - `docx_pdf.py`: Bi-directional DOCX <-> PDF transformations using Python standard library `zipfile` and `xml.etree.ElementTree`.
  - `xlsx_pdf.py`: Bi-directional XLSX <-> PDF transformations.
  - `pptx_pdf.py`: Bi-directional PPTX <-> PDF transformations.
  - `html_pdf.py`: Secure HTML-to-PDF parser with SSRF isolation.
  - `pdf_markdown.py`: PDF-to-CommonMark extractor with table and heading detection.
  - `pdf_pdfa.py`: ISO 19005-1 PDF/A-1b transformer and compliance validator.
  - `image_pdf.py`: Photographic JPEG/PNG to PDF compiler.
- `validators.py`:
  - Dedicated validators for PDF, DOCX, XLSX, PPTX, Markdown, and PDF/A.
- `manager.py`:
  - `ConversionManager`: central engine registry, conversion planning, input inspection, output validation, and temporary file management.

### 2.2 Integration into `StandardPdfEngine` and `JobService`
- Extend `StandardPdfEngine.SUPPORTED_TOOLS` to support conversion tools through the `ConversionManager`.
- Update `JobService`:
  - Resolve output file extension and MIME type dynamically from `toolId`.
  - Pass fidelity metadata and warnings into `JobResult.metadata`.
  - Ensure scratch file cleanup under all success and failure conditions.

### 2.3 Upload Intake & Storage Upgrades
- In `backend/app/api/v1/endpoints/upload.py`:
  - Support multi-format uploads (`.pdf`, `.docx`, `.doc`, `.pptx`, `.ppt`, `.xlsx`, `.xls`, `.html`, `.htm`, `.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp`).
  - Validate binary magic bytes per format.
- In `backend/app/storage/local_storage.py`:
  - Preserve appropriate file extensions on saved output artifacts.

### 2.4 Website Workspace & Client Upgrades
- In `website/lib/catalog.ts`:
  - Declare conversion capabilities and supported formats.
- In `website/lib/validation.ts`:
  - Add client validation for non-PDF input files when using conversion tools.
- In `website/components/workspace/`:
  - Provide preflight settings, conversion options, and fidelity limitation warnings.

---

## 3. Security, SSRF & Resource Safeguards

1. **HTML-to-PDF Security Sandbox:**
   - Deny external HTTP/HTTPS network requests.
   - Deny `file://` URIs and relative path traversal.
   - Deny private IPv4/IPv6 networks and cloud metadata (`169.254.169.254`).
   - Strip all `<script>` tags, inline scripts, and event handlers.
2. **OpenXML Security Safeguards:**
   - Refuse execution of embedded VBA macros in `.docm` / `.xlsm` / `vbaProject.bin`.
   - Prevent ZIP bomb attacks by verifying uncompressed file size limits.
   - Disable external entity expansion in XML parsing (XXE prevention).
3. **Execution Limits:**
   - Asynchronous timeout boundary: `settings.PROCESSING_TIMEOUT_SECONDS` (300 seconds).
   - Maximum upload size: 50MB.
   - Maximum document page count: 500 pages.

---

## 4. Testing & Verification Strategy

1. **Unit Tests:**
   - Test each converter in isolation (`test_conversion_docx.py`, `test_conversion_xlsx.py`, `test_conversion_pptx.py`, `test_conversion_html.py`, `test_conversion_markdown.py`, `test_conversion_pdfa.py`, `test_conversion_images.py`).
   - Test output validators with valid and corrupted outputs.
   - Test SSRF protection and macro detection.
2. **Integration Tests:**
   - End-to-end job submission through FastAPI TestClient.
   - Verify upload of non-PDF documents, job execution, status polling, and download of valid `.docx`, `.xlsx`, `.md`, and `.pdf` artifacts.
3. **Regression Tests:**
   - Ensure all Phase 1–8 functionality (`rotate-pdf`, `organize-pages`, `remove-pages`, `extract-pages`, mobile offline tools) remains 100% operational.
   - Verify all contract constraints pass `contracts/validate_catalog.py`.
