# Startup-PDF — Technical Boundaries & Known Limitations
## Phase 12 Architectural & Operational Disclosure

**Document ID:** DOC-LIM-001  
**Project:** Startup-PDF  
**Subsystem:** Cross-Platform (Website, Backend, Mobile)  
**Date:** 2026-11-21  

---

## 1. Purpose

In adherence to Startup-PDF's core engineering principle of transparent capability reporting, this document explicitly outlines the technical limits, operational boundaries, fidelity model, and planned capabilities of the platform as of Phase 12.

---

## 2. Processing Engine Capabilities

### 2.1 Online Backend (`backend/`)
- **Active Engines:**
  - `StandardPdfEngine` (ISO 32000-1 pure Python PDF page organization, document security, editing, forms, digital signatures, and comparison).
  - `StandardConversionEngine` (Pure Python document conversion and format fidelity engine).
- **Verified Operations (23 Tools):**
  1. `rotate-pdf`: Rotates all pages or custom page subsets (90°, 180°, 270° clockwise) with cumulative modulo 360 calculation.
  2. `organize-pages`: Re-indexes page order based on a validated 1-based permutation sequence.
  3. `remove-pages`: Removes specified page subsets (with safeguard preventing removal of all pages).
  4. `extract-pages`: Extracts specified pages into a new valid ISO 32000-1 document.
  5. `repair-pdf`: Performs best-effort structural XRef rebuild, `/Pages` root recovery, preamble junk-byte stripping, and output validation.
  6. `protect-pdf`: Applies ISO 32000-1 §7.6 standard 128-bit RC4/AES security handler with separate User and Owner passwords and permission masks.
  7. `unlock-pdf`: Decrypts authorized PDF documents using valid User or Owner passwords and permanently removes `/Encrypt` metadata.
  8. `redact-pdf`: Permanently purges underlying text tokens and glyphs from content streams, applies visual blackout overlays, and scrubs `/Info` metadata.
  9. `ocr-pdf`: Tunnels document through inspection (extractable text vs scanned raster), embeds searchable invisible text layers (`3 Tr`), and reports native engine availability.
  10. `edit-pdf`: Capability-aware PDF editing applying text overlays, PNG/JPEG image embeds, geometric shapes (rectangles, circles, lines, arrows), and standard annotations (highlights, strikeouts, freehand ink) with page-rotation coordinate normalization.
  11. `pdf-forms`: AcroForm field discovery, interactive field population (text, checkboxes, radio buttons, dropdowns), and explicit form flattening converting interactive widgets into static page streams.
  12. `sign-pdf`: Electronic visual stamps (drawn vectors, typed text, uploaded marks) and genuine ISO 32000-1 §12.8 detached PKCS#7 CMS digital signing with X.509 certificates and `/ByteRange` integrity verification.
  13. `compare-pdf`: Dual-document comparison auditing text line diffs (`difflib.SequenceMatcher`), page geometry changes, metadata differences, similarity scoring (0–100%), and downloadable summary PDF reports.
  14. `jpg-to-pdf`: Converts JPEG/PNG images into valid ISO 32000-1 PDF documents with proper dimensions and DPI scaling.
  15. `word-to-pdf`: Converts Word documents (`.docx`) to clean ISO 32000-1 PDF documents preserving headings, paragraphs, and tables.
  16. `powerpoint-to-pdf`: Converts PowerPoint presentations (`.pptx`) to landscape PDF slides preserving titles, body text, and slide order.
  17. `excel-to-pdf`: Converts Excel workbooks (`.xlsx`) to tabular PDF pages with dynamic column auto-fitting and gridline rendering.
  18. `html-to-pdf`: Converts HTML markup and web pages to PDF with strict SSRF filtering and clean semantic block rendering.
  19. `pdf-to-word`: Extracts text, headings, and tabular structures from PDF into cleanly formatted OpenXML (`.docx`) documents.
  20. `pdf-to-powerpoint`: Converts PDF pages into standard 16:9 presentation slides (`.pptx`) preserving text content and flow.
  21. `pdf-to-excel`: Extracts tabular grid data and columnar text from PDF into structured OpenXML (`.xlsx`) workbooks.
  22. `pdf-to-markdown`: Converts PDF content into clean CommonMark markdown with structured headings and tables.
  23. `pdf-to-pdfa`: Converts standard PDF documents into ISO 19005-1 (PDF/A-1b) compliant archival documents with XMP metadata and sRGB OutputIntents.
- **Other 10 Catalog Tools:** The backend accepts jobs for all canonical tools, but returns an explicit `ENGINE_UNDER_EVALUATION` status for unverified operations rather than producing mock or unverified outputs.

### 2.2 Mobile Application (`mobile/`)
- **Active Engine:** `DartPdfEngine` with pure Dart ISO 32000-1 parsing and manipulation.
- **Offline Operations (17 Tools):**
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
  14. `edit-pdf`
  15. `pdf-forms`
  16. `sign-pdf`
  17. `compare-pdf`
- **Network Independence:** Mobile tools execute 100% locally on device with zero network calls, zero analytics, and zero cloud fallback.

### 2.3 Planned Tools (10 Tools)
The remaining 10 tools are cataloged in `contracts/tool-catalog.json` with strict schemas, and are marked `planned` pending candidate engine evaluation.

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

### 3.5 PDF Content Editing, Forms & Document Intelligence (Phase 11)
- **Direct Body Text Reflow vs Capability-Aware Overlay Editing:**
  - PDFs are compiled vector graphics drawing formats (`BT ... ET`, `Tj`, `TJ`) where characters are explicitly placed at fixed Cartesian coordinates rather than stored in semantic paragraphs.
  - Startup-PDF enforces an honest capability model: arbitrary paragraph text reflow on arbitrary compiled third-party PDFs requires complete semantic font reconstruction and reverse-engineering of layout engines.
  - Adding new text callouts, shapes (rectangles, circles, lines, arrows), annotations (highlights, strikeouts, underlines), freehand drawings, and embedded images is cleanly supported via ISO 32000-1 overlay streams and `/Annots` dictionaries. Direct text replacement is supported where exact matching stream patterns exist.
- **Interactive AcroForms vs Dynamic Adobe XFA:**
  - Standard AcroForm fields (Text `/Tx`, Checkbox `/Btn`, Radio `/Btn`, Dropdown `/Ch`, List `/Ch`) are fully detected and interactive values are set with valid normal appearance stream (`/AP -> /N`) generation.
  - Proprietary Adobe XML Forms Architecture (XFA) dynamic packets are detected and surfaced with an explicit warning note (`Dynamic Adobe XFA Form Detected`). Dynamic XFA forms rely on Adobe's proprietary LiveCycle script engine and are not converted into static AcroForms silently.
- **Form Flattening Invariant:**
  - Flattening (`flatten: true`) permanently converts field `/AP` appearance streams directly into page `/Contents` streams and strips `/AcroForm` and widget annotations.
  - In compliance with product invariants, forms are never silently flattened during ordinary saving. Flattening must be explicitly confirmed by user intent.
- **Form Signature Widgets vs Cryptographic Signatures:**
  - AcroForm signature widgets (`/Sig`) are detected as form elements. Startup-PDF does not falsely claim a visual signature widget represents an authenticated cryptographic digital signature (e.g. PAdES/CMS X.509 certificates).
- **Page Rotation & Coordinate Space Normalization:**
  - Edits applied to rotated pages (`/Rotate 90`, `180`, `270`) are automatically transformed from visual top-left screen coordinates into unrotated PDF native lower-left coordinates, preserving correct visual placement regardless of viewer rotation state.

### 3.6 Digital Signatures, PDF Comparison & Document Security (Phase 12)
- **Visual Electronic Stamps vs Cryptographic Signatures:**
  - Startup-PDF clearly distinguishes between electronic visual stamps (drawings, typed names, image marks) and cryptographic digital signatures.
  - Electronic visual stamps are visual annotation appearances placed on page streams; they do not alter `/ByteRange` digests or provide cryptographic non-repudiation.
  - Cryptographic digital signing implements genuine ISO 32000-1 §12.8 detached PKCS#7 CMS signatures with exact SHA-256 byte hashing, DER encoding, and incremental trailer updates.
- **Certificate Handling & Identity Verification:**
  - Startup-PDF enables users to generate ephemeral 2048-bit RSA self-signed X.509 test certificates or provide their own PEM/DER certificates.
  - The platform does NOT invent or claim trusted Certificate Authority (CA) status or sign as a public Trust Service Provider.
  - Private keys and passwords are processed ephemerally in memory; they are never logged or stored to persistent disk.
- **Dual-Document Comparison Boundaries:**
  - Document comparison performs structural page extraction, metadata diffing, and extractable content stream line matching (`difflib.SequenceMatcher`).
  - Scanned image PDFs without extractable text streams are compared structurally (page dimensions, rotations, image counts) rather than pixel-level computer vision diffing.
  - Generates downloadable printable summary comparison reports adhering to ISO 32000-1.
- **Document Security Inspection:**
  - Decodes 32-bit `/P` permissions bitmasks according to ISO 32000-1 Table 22 without executing or cracking passwords.
  - Performs structural static discovery of active elements (`/JavaScript`, `/Launch`, `/EmbeddedFiles`, `/URI`) **strictly without executing any scripts or binaries**.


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
