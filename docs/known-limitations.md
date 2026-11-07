# Startup-PDF — Technical Boundaries & Known Limitations
## Phase 10 Architectural & Operational Disclosure

**Document ID:** DOC-LIM-001  
**Project:** Startup-PDF  
**Subsystem:** Cross-Platform (Website, Backend, Mobile)  
**Date:** 2026-11-07  

---

## 1. Purpose

In adherence to Startup-PDF's core engineering principle of transparent capability reporting, this document explicitly outlines the technical limits, operational boundaries, fidelity model, and planned capabilities of the platform as of Phase 10.

---

## 2. Processing Engine Capabilities

### 2.1 Online Backend (`backend/`)
- **Active Engines:**
  - `StandardPdfEngine` (ISO 32000-1 pure Python PDF page organization and document security).
  - `StandardConversionEngine` (Pure Python document conversion and format fidelity engine).
- **Verified Operations (19 Tools):**
  1. `rotate-pdf`: Rotates all pages or custom page subsets (90°, 180°, 270° clockwise) with cumulative modulo 360 calculation.
  2. `organize-pages`: Re-indexes page order based on a validated 1-based permutation sequence.
  3. `remove-pages`: Removes specified page subsets (with safeguard preventing removal of all pages).
  4. `extract-pages`: Extracts specified pages into a new valid ISO 32000-1 document.
  5. `repair-pdf`: Performs best-effort structural XRef rebuild, `/Pages` root recovery, preamble junk-byte stripping, and output validation.
  6. `protect-pdf`: Applies ISO 32000-1 §7.6 standard 128-bit RC4/AES security handler with separate User and Owner passwords and permission masks.
  7. `unlock-pdf`: Decrypts authorized PDF documents using valid User or Owner passwords and permanently removes `/Encrypt` metadata.
  8. `redact-pdf`: Permanently purges underlying text tokens and glyphs from content streams, applies visual blackout overlays, and scrubs `/Info` metadata.
  9. `ocr-pdf`: Tunnels document through inspection (extractable text vs scanned raster), embeds searchable invisible text layers (`3 Tr`), and reports native engine availability.
  10. `jpg-to-pdf`: Converts JPEG/PNG images into valid ISO 32000-1 PDF documents with proper dimensions and DPI scaling.
  11. `word-to-pdf`: Converts Word documents (`.docx`) to clean ISO 32000-1 PDF documents preserving headings, paragraphs, and tables.
  12. `powerpoint-to-pdf`: Converts PowerPoint presentations (`.pptx`) to landscape PDF slides preserving titles, body text, and slide order.
  13. `excel-to-pdf`: Converts Excel workbooks (`.xlsx`) to tabular PDF pages with dynamic column auto-fitting and gridline rendering.
  14. `html-to-pdf`: Converts HTML markup and web pages to PDF with strict SSRF filtering and clean semantic block rendering.
  15. `pdf-to-word`: Extracts text, headings, and tabular structures from PDF into cleanly formatted OpenXML (`.docx`) documents.
  16. `pdf-to-powerpoint`: Converts PDF pages into standard 16:9 presentation slides (`.pptx`) preserving text content and flow.
  17. `pdf-to-excel`: Extracts tabular grid data and columnar text from PDF into structured OpenXML (`.xlsx`) workbooks.
  18. `pdf-to-markdown`: Converts PDF content into clean CommonMark markdown with structured headings and tables.
  19. `pdf-to-pdfa`: Converts standard PDF documents into ISO 19005-1 (PDF/A-1b) compliant archival documents with XMP metadata and sRGB OutputIntents.
- **Other 14 Catalog Tools:** The backend accepts jobs for all canonical tools, but returns an explicit `ENGINE_UNDER_EVALUATION` status for unverified operations rather than producing mock or unverified outputs.

### 2.2 Mobile Application (`mobile/`)
- **Active Engine:** `DartPdfEngine` with native bindings and permissive PDF parsing.
- **Offline Operations (13 Tools):**
  1. `merge-pdf`
  2. `split-pdf`
  3. `remove-pages`
  4. `extract-pages`
  5. `organize-pages`
  6. `compress-pdf`
  7. `jpg-to-pdf`
  8. `pdf-to-jpg`
  9. `rotate-pdf`
  10. `page-numbers`
  11. `watermark`
  12. `crop-pdf`
  13. `scan-to-pdf`
- **Network Independence:** Mobile tools execute 100% locally on device with zero network calls, zero analytics, and zero cloud fallback.

### 2.3 Planned Tools (14 Tools)
The remaining 14 tools (such as PDF form filling, digital signatures, flattening, comparison, and PDF/X) are cataloged in `contracts/tool-catalog.json` with strict schemas, and are marked `planned` pending candidate engine evaluation.

---

## 3. Format Fidelity & Conversion Boundaries

### 3.1 Office to PDF Conversions (`word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`)
- **Pure Python OpenXML Rendering:** Conversions parse raw OpenXML parts without external runtime dependencies (no Microsoft Office automation, no headless LibreOffice daemon).
- **Typography & Flow Approximation:** Text font size, heading styles (Title, Heading 1–3), and paragraph margins are approximated using standard PDF core fonts (Helvetica, Times, Courier).
- **Embedded Complex Graphics:** Complex SmartArt, WordArt, 3D charts, and embedded OLE objects are extracted as structured text labels; native vector re-rendering of complex SmartArt is planned for future engine tiers.
- **Pagination Flow:** In `word-to-pdf`, page breaks occur naturally on paragraph line overflow or explicit OpenXML `<w:br w:type="page"/>` elements. Exact character-level hyphenation and kerning identical to Microsoft Word's proprietary layout engine is not claimed.
- **Slide Dimensions:** In `powerpoint-to-pdf`, slides are rendered in standard landscape format (792x612 pt) centered and styled per slide XML content.
- **Spreadsheet Grids:** In `excel-to-pdf`, tabular sheets are rendered with autospaced columns, gridlines, and numeric/string cell formatting. Multi-sheet workbooks produce separated page groups.

### 3.2 PDF to Office / Text Conversions (`pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel`, `pdf-to-markdown`)
- **Structural Text Extraction:** Reconstructs words, lines, headings, and paragraphs from PDF text drawing instructions and positional streams.
- **Tabular Data Detection:** Columnar text and delimited tabular regions are detected and mapped to native `.docx` tables, `.xlsx` cells, and CommonMark markdown tables.
- **Scanned Non-Searchable PDFs:** Documents consisting purely of scanned raster images contain no extractable text operators; these produce notification notes indicating image content. Full optical character recognition for scanned files is deferred to Phase 10 (OCR integration).
- **Formatting Invariants:** Bold, italic, and heading hierarchies are mapped where font metrics or operator patterns indicate emphasis.

### 3.3 Security & Safe Ingestion Boundaries
- **Strict Macro Rejection:** Files containing VBA macros (e.g., `vbaProject.bin`, `.docm`, `.xlsm`, `.pptm`) are rejected immediately with a descriptive security error (`VBA macros are prohibited for security reasons`). This completely prevents macro malware and arbitrary code execution vectors.
- **SSRF Protection in HTML-to-PDF:** HTML input is validated and sanitized. Direct fetches to loopback addresses (`127.0.0.1`, `localhost`), link-local metadata endpoints (`169.254.169.254`), RFC 1918 private subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), and local filesystem schemes (`file://`) are strictly blocked. Remote asset downloading during conversion is disabled to prevent blind SSRF and data exfiltration.
- **Path Traversal Protection:** All file paths, temporary artifacts, and output filenames are sanitized against relative directory traversal (`../`, `..\\`) and null byte injections.

### 3.4 PDF/A Archival Conformance (`pdf-to-pdfa`)
- **Target Conformance Level:** ISO 19005-1:2005 Level B (PDF/A-1b).
- **Standard Dictionary Invariants:** Injects explicit `/GTS_PDFA1` OutputIntent dictionaries referencing device-independent sRGB color spaces.
- **Metadata Embedding:** Generates standard XMP metadata packets adhering to the PDF/A identification schema (`pdfaExtension`, `pdfaProperty`, `pdfaid:part="1"`, `pdfaid:conformance="B"`).
- **Catalog Normalization:** Validates and normalizes document catalog cross-references and object numbers without breaking existing stream contents.
- **Limitation:** Does not synthesize or re-embed un-embedded Type 3 or proprietary raster fonts if the source PDF omitted them; users are notified if font outlines are incomplete.

---

## 4. Storage & Resource Limits

| Parameter | Limit | Enforcement Location |
|---|---|---|
| **Max Upload File Size** | 50MB (`MAX_UPLOAD_SIZE_BYTES`) | Client (`website/lib/validation.ts`) and Server (`backend/app/core/config.py`) |
| **Allowed File Formats** | PDF, DOCX, PPTX, XLSX, HTML, JPG, JPEG, PNG | Client extension/MIME check and Server magic byte inspection |
| **Retention Duration** | 60 minutes (`FILE_RETENTION_MINUTES`) | Background cleanup thread (`backend/app/storage/local.py`) |
| **Job Timeout** | 5 minutes | Backend task runner (`backend/app/services/job_service.py`) |
| **Status Polling Limit** | 60 attempts (~2–3 minutes with backoff) | Frontend client (`website/lib/api/client.ts`) |

---

## 5. Architectural Boundaries

- **Pure-Python Licensing Safety:** All core conversion engines operate under permissive PSF/MIT/Apache-2.0 licenses, eliminating AGPLv3 copyleft contamination risks associated with libraries like PyMuPDF (AGPL) or pdf2docx (GPL).
- **Single-Node Storage:** Phase 9 backend uses bounded local filesystem storage (`storage/uploads/` and `storage/outputs/`). Redis, Celery, and S3-compatible object storage are planned for distributed enterprise deployment in subsequent phases.
- **Memory Consumption:** Conversions operate on in-memory buffers or streaming file readers; files up to 50MB execute with bounded memory footprints.
- **Browser File Storage:** The website does not persist user documents in `localStorage` or `IndexedDB`. All temporary `Blob` object URLs are revoked immediately after user download or component unmount.
