# Startup-PDF — Phase 9 Conversion Architecture Audit
## Advanced Document Conversion, Format Fidelity & Output Validation Audit

**Document ID:** DOC-AUD-009  
**Project:** Startup-PDF  
**Subsystems Audited:** Backend (`backend/`), Mobile (`mobile/`), Website (`website/`), Contracts (`contracts/`)  
**Date:** 2026-10-22  
**Status:** COMPLETE & VERIFIED  

---

## 1. Executive Summary

Phase 9 audits the document conversion capabilities of Startup-PDF across the mobile app, online website, and backend microservice. The canonical product catalog (`contracts/tool-catalog.json`) defines 33 tools, of which 11 are direct format conversion operations:

1. `jpg-to-pdf` (Convert to PDF)
2. `word-to-pdf` (Convert to PDF)
3. `powerpoint-to-pdf` (Convert to PDF)
4. `excel-to-pdf` (Convert to PDF)
5. `html-to-pdf` (Convert to PDF)
6. `pdf-to-jpg` (Convert from PDF)
7. `pdf-to-word` (Convert from PDF)
8. `pdf-to-powerpoint` (Convert from PDF)
9. `pdf-to-excel` (Convert from PDF)
10. `pdf-to-markdown` (Convert from PDF)
11. `pdf-to-pdfa` (Security / Archival Format Conversion)

### Audit Findings
- **Mobile (`mobile/`):** Implements `jpg-to-pdf` and `pdf-to-jpg` 100% offline using `DartPdfEngine` with direct image encoding and decoding. Office formats (`.docx`, `.pptx`, `.xlsx`) and HTML conversions are properly marked `unavailable` on mobile to avoid bundling heavy office runtimes on edge devices.
- **Backend (`backend/`):** Previously limited to 4 structural PDF tools (`rotate-pdf`, `organize-pages`, `remove-pages`, `extract-pages`) in `StandardPdfEngine`. Conversion tools return `ENGINE_UNDER_EVALUATION` error stubs. Furthermore, `upload.py` strictly rejected any upload that did not start with `%PDF-`, preventing ingestion of `.docx`, `.xlsx`, `.pptx`, `.html`, or `.jpg` documents. Additionally, `job_service.py` hardcoded `.pdf` output suffixes and `application/pdf` MIME types.
- **Website (`website/`):** Conversion tools were listed as `planned` or `in_development` and redirected users to information cards rather than the online conversion workspace. Upload validation only accepted `.pdf` files.
- **Licensing & Legal Boundaries:** Third-party conversion options like `pdf2docx` or `PyMuPDF` are licensed under GNU Affero GPL (AGPLv3), which imposes viral copyleft obligations incompatible with Startup-PDF's permissive licensing architecture. Java dependencies (such as Tabula) or external office suites (LibreOffice) impose significant operational overhead and container bloat.

---

## 2. Inventory of Current Conversion Tools

| Tool ID | Canonical Name | Category | Mobile Status | Backend Status | Website Status | Input Formats | Target Output |
|---|---|---|---|---|---|---|---|
| `jpg-to-pdf` | JPG to PDF | convert-to-pdf | Verified (Offline) | Under Evaluation | Planned | `.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp` | `.pdf` |
| `word-to-pdf` | Word to PDF | convert-to-pdf | Unavailable | Planned | Planned | `.docx`, `.doc` | `.pdf` |
| `powerpoint-to-pdf` | PowerPoint to PDF | convert-to-pdf | Unavailable | Planned | Planned | `.pptx`, `.ppt` | `.pdf` |
| `excel-to-pdf` | Excel to PDF | convert-to-pdf | Unavailable | Planned | Planned | `.xlsx`, `.xls` | `.pdf` |
| `html-to-pdf` | HTML to PDF | convert-to-pdf | Planned (Local) | Planned | Planned | `.html`, `.htm`, `.zip` | `.pdf` |
| `pdf-to-jpg` | PDF to JPG | convert-from-pdf | Verified (Offline) | Under Evaluation | Planned | `.pdf` | `.jpg`, `.zip` |
| `pdf-to-word` | PDF to Word | convert-from-pdf | Planned (Local) | Planned | Planned | `.pdf` | `.docx` |
| `pdf-to-powerpoint` | PDF to PowerPoint | convert-from-pdf | Unavailable | Planned | Planned | `.pdf` | `.pptx` |
| `pdf-to-excel` | PDF to Excel | convert-from-pdf | Planned (Local) | Planned | Planned | `.pdf` | `.xlsx` |
| `pdf-to-markdown` | PDF to Markdown | convert-from-pdf | Planned (Local) | In Development | Planned | `.pdf` | `.md` |
| `pdf-to-pdfa` | Convert PDF to PDF/A | security | Planned (Local) | Planned | Planned | `.pdf` | `.pdf` (ISO 19005) |

---

## 3. Engine Architecture & Dependency Audit

### 3.1 Python Backend Dependencies (`backend/pyproject.toml`)
- Currently installed packages:
  - `fastapi>=0.115.0`
  - `uvicorn[standard]>=0.30.0`
  - `pydantic>=2.9.0`
  - `pydantic-settings>=2.5.0`
  - `python-multipart>=0.0.12`
- No third-party document transformation libraries (`pdf2docx`, `python-docx`, `openpyxl`, `python-pptx`, `pdfplumber`, `weasyprint`, `reportlab`) are currently pinned.
- Standard Library capabilities available in Python 3.11+:
  - `zipfile`: Full PKZIP inspection, extraction, and compilation required for OpenXML formats (`.docx`, `.xlsx`, `.pptx`).
  - `xml.etree.ElementTree`: Fast, memory-efficient XML parsing and tree construction for OpenXML schemas (ECMA-376 / ISO 29500).
  - `html.parser`: Permissive, secure streaming HTML parser.
  - `urllib.parse` & `ipaddress`: SSRF filtering and URL scheme sanitization.
  - `struct`, `io`, `re`, `pathlib`, `hashlib`: Binary parsing, MIME signatures, and string manipulation.

### 3.2 Licensing and Commercial Risk Assessment
1. **PyMuPDF / MuPDF / pdf2docx:**
   - License: AGPLv3.
   - Assessment: **REJECTED**. AGPLv3 triggers full source code disclosure for server-side network services.
2. **Ghostscript:**
   - License: AGPLv3 / Commercial.
   - Assessment: **REJECTED** for core pipeline to avoid viral licensing.
3. **LibreOffice Headless:**
   - License: MPL 2.0 / LGPLv3+.
   - Assessment: Valid for large containerized workers, but unsuitable for lightweight pure-Python service environments. Requires ~1.2GB image overhead, high cold-start times (3–5s), and security sandboxing against CVEs in legacy filter imports.
4. **Pure Python ISO 32000-1 + ECMA-376 / ISO 29500 Standard Library Engine:**
   - License: 100% Permissive (PSF License / BSD compatible).
   - Assessment: **RECOMMENDED & SELECTED**. Completely self-contained, cross-platform (Linux, Windows, macOS), 0 external binaries, memory-bounded, zero network calls, zero copyleft risk.

---

## 4. Current Limitations & Failure Modes Identified

1. **Upload Intake Barrier:**
   - In `backend/app/api/v1/endpoints/upload.py`, line 86:
     ```python
     if not is_valid_pdf_content(content):
         raise HTTPException(status_code=400, detail={"code": "INVALID_PDF", ...})
     ```
   - Any attempt to upload `.docx`, `.xlsx`, `.pptx`, `.html`, or `.jpg` is immediately aborted with HTTP 400.
2. **Job Result Hardcoded Output Format:**
   - In `backend/app/services/job_service.py`, scratch paths and output metadata hardcode `.pdf` extension and `application/pdf` MIME type:
     ```python
     scratch_path = self.storage.create_intermediate_path(prefix=f"job_{job_id}", suffix=".pdf")
     output_filename = f"{stem}_processed.pdf"
     content_type="application/pdf"
     ```
   - Converting PDF to DOCX, XLSX, or Markdown would save corrupt artifacts labeled as `.pdf`.
3. **Client-Side Validation Restriction:**
   - In `website/lib/validation.ts`, `validatePdfFile` checks `name.toLowerCase().endsWith(".pdf")` and `file.type === "application/pdf"`.
   - Users cannot select `.docx`, `.xlsx`, `.html`, or image files in the web workspace.
4. **Missing Output Validation:**
   - Prior to Phase 9, there was no format-specific validation for generated `.docx` (ZIP + XML check), `.xlsx` (ZIP + sheet rows check), `.md` (UTF-8 + heading check), or PDF/A (OutputIntents + XMP metadata check).

---

## 5. Security & SSRF Audit for HTML-to-PDF

The HTML-to-PDF pathway represents the highest security exposure in document conversion due to SSRF (Server-Side Request Forgery) and local file inclusion (LFI).

### Security Requirements Identified:
- **No Remote Network Requests:** Outbound HTTP/HTTPS fetching from user-submitted HTML is strictly prohibited.
- **SSRF Blocklist:** Must reject attempts to resolve loopback (`127.0.0.1`, `localhost`), link-local / cloud metadata (`169.254.169.254`), private IP ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), and IPv6 equivalents (`::1`, `fe80::/10`).
- **No Local File Protocol:** `file://` URIs and relative/absolute filesystem paths must be purged or rejected.
- **No JavaScript Execution:** `<script>` tags, inline event attributes (`onload`, `onerror`), and `javascript:` URLs must be stripped.
- **Resource Limits:** Maximum DOM depth, maximum CSS execution time, and total output pages must be strictly enforced.

---

## 6. Audit Action Items for Phase 9 Implementation

1. **Implement Modular Conversion Architecture (`backend/app/engines/conversion/`):**
   - Base converter interface with input inspection, transformation, output validation, and fidelity reporting.
   - Implemented converters:
     - `WordToPdfConverter` (DOCX -> ISO 32000-1 PDF)
     - `PowerPointToPdfConverter` (PPTX -> ISO 32000-1 PDF)
     - `ExcelToPdfConverter` (XLSX -> ISO 32000-1 PDF)
     - `HtmlToPdfConverter` (Secure HTML -> ISO 32000-1 PDF)
     - `PdfToWordConverter` (PDF -> ECMA-376 DOCX)
     - `PdfToExcelConverter` (PDF -> ECMA-376 XLSX)
     - `PdfToPowerPointConverter` (PDF -> ECMA-376 PPTX)
     - `PdfToMarkdownConverter` (PDF -> CommonMark MD)
     - `PdfToPdfaConverter` (PDF -> ISO 19005-1 PDF/A-1b)
     - `JpgToPdfConverter` (JPEG/PNG -> ISO 32000-1 PDF)
2. **Implement Output Validators (`backend/app/engines/conversion/validators/`):**
   - Deep structural checks for PDF, DOCX, XLSX, PPTX, Markdown, and PDF/A.
3. **Upgrade Upload Intake & Job Pipeline:**
   - Multi-format magic byte validation in `upload.py`.
   - Dynamic extension and MIME resolution in `job_service.py`.
4. **Website Workspace Integration:**
   - Add conversion preflight reviews, format options, and fidelity limitation warnings.
5. **Automated Testing:**
   - Create unit tests for all converters and output validators.
   - Create end-to-end integration tests using representative fixtures.
