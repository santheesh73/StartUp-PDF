# Startup-PDF — Phase 9 Conversion Testing Strategy & Verification Evidence
## Automated Unit, Integration & Invariant Test Suite Execution

**Document ID:** DOC-TST-009  
**Project:** Startup-PDF  
**Scope:** Backend (`backend/tests/test_conversions.py`), Website (`website/tests/conversions.test.ts`), Engine Adapters  
**Date:** 2026-10-24  
**Status:** COMPLETE & VERIFIED  

---

## 1. Testing Strategy Overview

Phase 9 implements a comprehensive multi-layered testing methodology to verify all 10 document conversion paths. Every test executes against real, deterministic document fixtures—no mock objects or simulated outputs are accepted as proof of conversion success.

### Test Architecture Layers
1. **Input Format & Security Boundary Tests:**
   - Magic byte verification for JPEG (`\xff\xd8\xff`), PNG (`\x89PNG`), PKZIP (`PK\x03\x04`), and PDF (`%PDF-`).
   - Rejection of corrupt archives, empty files (0 bytes), and oversized inputs (>50MB).
   - SSRF attack vectors (loopback `127.0.0.1`, cloud metadata `169.254.169.254`, `file://` local file inclusion).
   - Embedded macro detection (`word/vbaProject.bin`).
2. **Engine Conversion Execution Tests:**
   - Real transformation through `ConversionManager` and individual converter adapters.
   - Non-destructive execution: source input files remain completely unmodified on disk.
   - Resource-bound execution: timeouts and intermediate scratch cleanup are verified.
3. **Structural Output Invariant Validation:**
   - `DocumentOutputValidator.validate_pdf`: verifies header magic, indirect object syntax, xref table, startxref, EOF marker, and exact page counts.
   - `DocumentOutputValidator.validate_docx`: unzips output package and parses `word/document.xml` using ElementTree to verify body, paragraph, and run tags.
   - `DocumentOutputValidator.validate_xlsx`: unzips output package and verifies workbook XML and worksheet sheetData row/cell structures.
   - `DocumentOutputValidator.validate_pptx`: unzips output package and parses slide XML to verify presentation tree and text bodies.
   - `DocumentOutputValidator.validate_markdown`: verifies UTF-8 decoding, CommonMark syntax, and absence of private local path leaks.
   - `DocumentOutputValidator.validate_pdfa`: verifies `/OutputIntents` dictionary, sRGB color condition, XMP `pdfaid` namespace, and absence of prohibited `/JavaScript` or `/Launch` keys.
4. **Website Client-Side Tests:**
   - Format validation via `validateToolFile` for all 10 tools.
   - Tool catalog capability resolution.
   - Upload error handling and lifecycle polling abort controls.

---

## 2. Test Fixture Suite

All test fixtures are generated deterministically in memory or within isolated temporary directory sandboxes (`pytest` `tmp_path` fixture):

| Fixture Name | Format | Structure & Invariants Tested |
|---|---|---|
| `minimal_jpeg` | `.jpg` | Baseline DCT SOF0 marker, 100x100 RGB image |
| `minimal_docx` | `.docx` | PKZIP archive, `[Content_Types].xml`, `word/document.xml` with multiple paragraphs |
| `macro_docx` | `.docx` | PKZIP archive containing `word/vbaProject.bin` executable macro |
| `minimal_pptx` | `.pptx` | PKZIP archive, 3 discrete slides in `ppt/slides/` with text shapes |
| `minimal_xlsx` | `.xlsx` | PKZIP archive, tabular grid in `xl/worksheets/sheet1.xml` with headers and data rows |
| `minimal_html` | `.html` | Semantic HTML with `<h1>`, `<p>`, `<hr>`, and `<table>` |
| `ssrf_loopback_html` | `.html` | Malicious HTML with `<img src="http://127.0.0.1:8080/secret"/>` |
| `ssrf_meta_html` | `.html` | Malicious HTML with `<a href="http://169.254.169.254/..."/>` |
| `lfi_file_html` | `.html` | Malicious HTML with `<img src="file:///etc/passwd"/>` |
| `minimal_pdf` | `.pdf` | ISO 32000-1 compliant single-page PDF with text stream |

---

## 3. Automated Test Evidence Matrix

The automated test suite in `backend/tests/test_conversions.py` and `website/tests/conversions.test.ts` executes the following test cases:

| Suite | Test Case | Target Tool | Verification Performed | Expected Result | Result |
|---|---|---|---|---|---|
| Backend | `test_jpg_to_pdf_conversion` | `jpg-to-pdf` | Full conversion, page count, PDF signature | `OutputValidationError` absent; valid PDF | PASS |
| Backend | `test_word_to_pdf_conversion` | `word-to-pdf` | Paragraph flow, heading detection, PDF syntax | Valid PDF with detected paragraphs | PASS |
| Backend | `test_word_to_pdf_rejects_macros` | `word-to-pdf` | Macro security guard on `vbaProject.bin` | `SecurityViolationError` raised | PASS |
| Backend | `test_powerpoint_to_pdf_conversion` | `powerpoint-to-pdf` | 3 slides -> 3 PDF pages (16:9 widescreen) | Valid 3-page PDF with 960x540 MediaBox | PASS |
| Backend | `test_excel_to_pdf_conversion` | `excel-to-pdf` | Tabular grid rows and horizontal gridlines | Valid landscape PDF report (792x612) | PASS |
| Backend | `test_html_to_pdf_conversion` | `html-to-pdf` | Semantic tags, headings, table rendering | Valid PDF document | PASS |
| Backend | `test_html_to_pdf_blocks_ssrf_and_lfi` | `html-to-pdf` | Loopback, 169.254.169.254, and file:// | `SecurityViolationError` raised on all 3 | PASS |
| Backend | `test_pdf_to_word_conversion` | `pdf-to-word` | Text extraction, PKZIP DOCX assembly | Valid ECMA-376 DOCX package | PASS |
| Backend | `test_pdf_to_powerpoint_conversion` | `pdf-to-powerpoint` | Slide shape assembly, PKZIP PPTX | Valid ECMA-376 PPTX presentation | PASS |
| Backend | `test_pdf_to_excel_conversion` | `pdf-to-excel` | Pipe table row extraction into cells | Valid ECMA-376 XLSX workbook | PASS |
| Backend | `test_pdf_to_markdown_conversion` | `pdf-to-markdown` | Heading sizing (#, ##), pipe table, leak check | Clean CommonMark without local paths | PASS |
| Backend | `test_pdf_to_pdfa_conversion` | `pdf-to-pdfa` | OutputIntents, XMP pdfaid, token purge | Valid ISO 19005-1 PDF/A-1b | PASS |
| Backend | `test_conversion_manager_and_standard_engine_dispatch` | All 10 tools | Registration and capability checks | All 10 conversion tools supported | PASS |
| Website | `validateToolFile input format validation` | All 10 tools | Extension & MIME filtering per tool | Correctly accepts allowed; rejects others | PASS |
| Website | `Conversion Catalog Capabilities` | All 10 tools | Online readiness and categorization | All 10 tools have `isOnlineSupported: true` | PASS |

---

## 4. Regression Safeguards & Parity

To prevent regressions against verified functionality from Phases 1–8:
1. `backend/tests/test_standard_engine.py`: 4 core PDF tools (`rotate-pdf`, `organize-pages`, `remove-pages`, `extract-pages`) continue to pass.
2. `backend/tests/test_contracts_and_catalog.py`: Exact 33-tool catalog count and schema invariants remain 100% compliant.
3. `website/tests/validation.test.ts`: PDF signature and rotation parameter validators remain untouched.
4. `website/tests/workspace-lifecycle.test.ts`: Async job creation, polling, and abort workflows remain fully operational.
