# Canonical 33-Tool Product Inventory

**Document ID:** PROD-INV-001  
**Project:** Startup-PDF  
**Catalog Version:** 1.0.0  
**Phase:** 1 of 14

---

## 1. Overview & Catalog Integrity

This document forms the single source of truth for the complete suite of 33 PDF productivity tools planned for Startup-PDF. All 33 tools are represented identically in `contracts/tool-catalog.json`.

In accordance with our core engineering principles, **no tool is marked as `implemented` or `verified` in Phase 1.** Every tool is honestly cataloged as either `under_evaluation` (15 tools prioritized for early technical spikes) or `planned` (18 tools scheduled for subsequent implementation phases).

---

## 2. Category 1: Organize PDF (6 Tools)

### 1. Merge PDF (`merge-pdf`)
- **Category:** Organize PDF
- **Description:** Combine multiple PDF documents into a single cohesive document with custom page sequencing.
- **Inputs:** Multiple `.pdf` files.
- **Output:** Single merged `.pdf` document.
- **Mobile Feasibility:** `Offline-Feasible` (via PDFium FFI or Dart PDF).
- **Online Feasibility:** `Feasible Backend` (via `pikepdf`).
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Preserves bookmark trees and outlines; updates XRef table; zeroes out intermediate memory buffers.

### 2. Split PDF (`split-pdf`)
- **Category:** Organize PDF
- **Description:** Divide a single PDF document into separate files by page ranges, odd/even pages, or into individual single-page documents.
- **Inputs:** Single `.pdf` file + page range configuration.
- **Output:** Individual `.pdf` files packaged into a `.zip` archive.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Validates page boundaries; protects against ZipSlip vulnerability during extraction.

### 3. Remove Pages (`remove-pages`)
- **Category:** Organize PDF
- **Description:** Delete specific unwanted or blank pages from an existing PDF file.
- **Inputs:** Single `.pdf` file + list of page indices to delete.
- **Output:** Single sanitized `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Refuses deletion if all pages are selected; cleanly unlinks orphan page objects.

### 4. Extract Pages (`extract-pages`)
- **Category:** Organize PDF
- **Description:** Pull out selected pages into a standalone, independent PDF document.
- **Inputs:** Single `.pdf` file + page numbers.
- **Output:** Single new `.pdf` file containing only the extracted pages.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Decouples shared font resources to prevent oversized output files.

### 5. Organize/Reorder Pages (`organize-pages`)
- **Category:** Organize PDF
- **Description:** Visual interactive interface to rearrange, duplicate, delete, and rotate pages in real time.
- **Inputs:** Single `.pdf` file.
- **Output:** Re-sequenced `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Generates low-resolution thumbnails with memory caching; commits modifications into a new file.

### 6. Scan to PDF (`scan-to-pdf`)
- **Category:** Organize PDF
- **Description:** Capture paper documents via device camera, detect edges, correct perspective, and compile to PDF.
- **Inputs:** Camera frame captures or image files (`.jpg`, `.png`, `.heic`).
- **Output:** Clean multi-page `.pdf` file.
- **Mobile Feasibility:** `Feasible with Bundle` (Google ML Kit Document Scanner).
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Auto-crop quadrilateral perspective; apply binarization/clean filters; purge raw photos from disk.

---

## 3. Category 2: Optimize PDF (3 Tools)

### 7. Compress PDF (`compress-pdf`)
- **Category:** Optimize PDF
- **Description:** Shrink file size through image downsampling, DCT/Flate recompression, and font deduplication.
- **Inputs:** Single `.pdf` file + compression level profile (Low, Medium, High).
- **Output:** Reduced `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend` (`pikepdf` / QPDF).
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Preserves text vectors; delivers measurable size reduction without visible artifacting at medium preset.

### 8. Repair PDF (`repair-pdf`)
- **Category:** Optimize PDF
- **Description:** Analyze and recover readable objects from corrupted, truncated, or broken PDF documents.
- **Inputs:** Damaged `.pdf` file.
- **Output:** Repaired `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Reconstructs invalid XRef streams; reports unrecoverable data cleanly without unhandled crashes.

### 9. OCR PDF (`ocr-pdf`)
- **Category:** Optimize PDF
- **Description:** Recognize optical text in scanned images and synthesize an invisible, selectable text layer.
- **Inputs:** Scanned `.pdf` file.
- **Output:** Searchable `.pdf` with underlying text coordinates.
- **Mobile Feasibility:** `Feasible with Bundle` (ML Kit Text Recognition on-device).
- **Online Feasibility:** `Feasible Backend` (Tesseract 5 + `ocrmypdf`).
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Matches bounding boxes with underlying raster characters; supports multi-lingual dictionaries.

---

## 4. Category 3: Convert to PDF (5 Tools)

### 10. JPG to PDF (`jpg-to-pdf`)
- **Category:** Convert to PDF
- **Description:** Convert JPEG, PNG, WEBP, and BMP images into standardized PDF files.
- **Inputs:** Single or batch image files.
- **Output:** Multi-page `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible` (Dart `pdf` / image packages).
- **Online Feasibility:** `Feasible Backend` (Pillow + `pikepdf`).
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Respects EXIF orientation tags; allows custom page sizing and margins.

### 11. Word to PDF (`word-to-pdf`)
- **Category:** Convert to PDF
- **Description:** Convert Microsoft Word (`.docx`, `.doc`) documents into standardized PDF.
- **Inputs:** `.docx`, `.doc`.
- **Output:** High-fidelity `.pdf`.
- **Mobile Feasibility:** `Cloud-Only`.
- **Online Feasibility:** `Feasible Backend` (LibreOffice headless in Docker).
- **Network Rule:** `Network Required`.
- **Status:** `planned`
- **Acceptance Criteria:** Refuses execution of VBA macros; accurately renders complex tables and typographic styles.

### 12. PowerPoint to PDF (`powerpoint-to-pdf`)
- **Category:** Convert to PDF
- **Description:** Convert Microsoft PowerPoint presentations (`.pptx`, `.ppt`) into PDF slides.
- **Inputs:** `.pptx`, `.ppt`.
- **Output:** Landscape `.pdf` document.
- **Mobile Feasibility:** `Cloud-Only`.
- **Online Feasibility:** `Feasible Backend` (LibreOffice headless in Docker).
- **Network Rule:** `Network Required`.
- **Status:** `planned`
- **Acceptance Criteria:** Maps slides 1:1 to PDF pages in widescreen (16:9) or standard (4:3) formats.

### 13. Excel to PDF (`excel-to-pdf`)
- **Category:** Convert to PDF
- **Description:** Convert Microsoft Excel spreadsheets (`.xlsx`, `.xls`) into printable PDF reports.
- **Inputs:** `.xlsx`, `.xls`.
- **Output:** Paginated `.pdf` file.
- **Mobile Feasibility:** `Cloud-Only`.
- **Online Feasibility:** `Feasible Backend` (LibreOffice headless).
- **Network Rule:** `Network Required`.
- **Status:** `planned`
- **Acceptance Criteria:** Formats print areas; avoids external Dynamic Data Exchange (DDE) execution.

### 14. HTML to PDF (`html-to-pdf`)
- **Category:** Convert to PDF
- **Description:** Render HTML content, CSS print styles, and web pages to formatted PDF.
- **Inputs:** `.html` file or web URL.
- **Output:** Paginated `.pdf` file.
- **Mobile Feasibility:** `Under Investigation`.
- **Online Feasibility:** `Feasible Backend` (Playwright / Chromium headless).
- **Network Rule:** `Network Required`.
- **Status:** `planned`
- **Acceptance Criteria:** Total SSRF mitigation; strictly disables access to loopback (127.0.0.1) and internal network IPs.

---

## 5. Category 4: Convert from PDF (5 Tools)

### 15. PDF to JPG (`pdf-to-jpg`)
- **Category:** Convert from PDF
- **Description:** Render PDF pages into high-resolution JPG or PNG images.
- **Inputs:** Single `.pdf` file.
- **Output:** `.zip` archive containing numbered image files.
- **Mobile Feasibility:** `Offline-Feasible` (PDFium page rasterizer).
- **Online Feasibility:** `Feasible Backend` (`pdftoppm`).
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Configurable resolution (72, 150, 300 DPI); memory streaming prevents crashes on 100+ page files.

### 16. PDF to Word (`pdf-to-word`)
- **Category:** Convert from PDF
- **Description:** Parse text and visual layout from PDF into editable Microsoft Word (`.docx`).
- **Inputs:** Single `.pdf` file.
- **Output:** `.docx` document.
- **Mobile Feasibility:** `Under Investigation`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Network Required`.
- **Status:** `planned`
- **Acceptance Criteria:** Preserves text flow, paragraphs, and tabular structures without converting all pages into raw bitmaps.

### 17. PDF to PowerPoint (`pdf-to-powerpoint`)
- **Category:** Convert from PDF
- **Description:** Convert PDF presentation pages into editable Microsoft PowerPoint (`.pptx`) slides.
- **Inputs:** Single `.pdf` file.
- **Output:** `.pptx` presentation.
- **Mobile Feasibility:** `Cloud-Only`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Network Required`.
- **Status:** `planned`
- **Acceptance Criteria:** Renders slides with vector shapes and image overlays.

### 18. PDF to Excel (`pdf-to-excel`)
- **Category:** Convert from PDF
- **Description:** Detect tables and numerical grids in PDF and output editable `.xlsx` spreadsheets.
- **Inputs:** Single `.pdf` file.
- **Output:** `.xlsx` spreadsheet.
- **Mobile Feasibility:** `Under Investigation`.
- **Online Feasibility:** `Feasible Backend` (`pdfplumber` / Camelot).
- **Network Rule:** `Network Required`.
- **Status:** `planned`
- **Acceptance Criteria:** Correctly parses rows, columns, and numerical cell values.

### 19. PDF to PDF/A (`pdf-to-pdfa`)
- **Category:** Convert from PDF
- **Description:** Convert PDF to ISO 19005 compliant archiving standard (PDF/A-1b, PDF/A-2b).
- **Inputs:** Single `.pdf` file.
- **Output:** Compliant `.pdf` archive.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend` (QPDF / Ghostscript substitute).
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Embeds all missing fonts and color profiles; passes VeraPDF audit profile.

---

## 6. Category 5: Edit PDF (6 Tools)

### 20. Rotate PDF (`rotate-pdf`)
- **Category:** Edit PDF
- **Description:** Rotate all or specific pages by 90, 180, or 270 degrees.
- **Inputs:** Single `.pdf` file + rotation specification.
- **Output:** Rotated `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Modifies `/Rotate` dictionary tags; updates annotation bounding matrices.

### 21. Page Numbers (`page-numbers`)
- **Category:** Edit PDF
- **Description:** Stamp formatted page numbers onto headers or footers across document pages.
- **Inputs:** Single `.pdf` file + numbering options (position, font, offset).
- **Output:** Numbered `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Renders cleanly above existing page contents without obliterating vector illustrations.

### 22. Watermark (`watermark`)
- **Category:** Edit PDF
- **Description:** Apply custom text or image watermarks with transparency and rotation across pages.
- **Inputs:** Single `.pdf` file + watermark configuration.
- **Output:** Watermarked `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Supports configurable alpha transparency (0-100%) and 45-degree diagonal placement.

### 23. Crop PDF (`crop-pdf`)
- **Category:** Edit PDF
- **Description:** Visually trim margins or crop page dimensions.
- **Inputs:** Single `.pdf` file + crop box coordinates.
- **Output:** Cropped `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Updates `/CropBox` and `/MediaBox` correctly; handles uniform or per-page crop boxes.

### 24. Edit PDF (`edit-pdf`)
- **Category:** Edit PDF
- **Description:** Freehand drawing, text callouts, shapes, and highlights on PDF pages.
- **Inputs:** Single `.pdf` file + vector annotation commands.
- **Output:** Annotated `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Writes compliant PDF annotation objects (`/Annots`); maintains vector clarity.

### 25. PDF Forms (`pdf-forms`)
- **Category:** Edit PDF
- **Description:** Fill interactive AcroForms or flatten form fields into static page content.
- **Inputs:** Form-enabled `.pdf` file + field values.
- **Output:** Populated or flattened `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Handles text inputs, checkboxes, and radio buttons; produces read-only flattened output on demand.

---

## 7. Category 6: PDF Security (5 Tools)

### 26. Unlock PDF (`unlock-pdf`)
- **Category:** PDF Security
- **Description:** Remove owner or user security passwords from protected PDFs given valid credentials.
- **Inputs:** Encrypted `.pdf` file + decryption password.
- **Output:** Decrypted `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Zero disk persistence or plaintext logging of passphrases; strips encryption dictionary upon authentication.

### 27. Protect PDF (`protect-pdf`)
- **Category:** PDF Security
- **Description:** Encrypt document with AES-256 cipher and set granular user permissions (print, copy, edit).
- **Inputs:** Single `.pdf` file + user/owner passwords + permission flags.
- **Output:** AES-256 encrypted `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Uses standard ISO 32000-2 AES-256; strictly rejects obsolete RC4 ciphers.

### 28. Sign PDF (`sign-pdf`)
- **Category:** PDF Security
- **Description:** Apply cryptographic digital signatures (PAdES / PKCS#7) with X.509 certificates or visual signature marks.
- **Inputs:** Single `.pdf` file + visual mark or cryptographic certificate.
- **Output:** Cryptographically signed `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend` (`pyHanko`).
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Private keys remain in secure hardware enclave; verifies ByteRange checksum validity.

### 29. Redact PDF (`redact-pdf`)
- **Category:** PDF Security
- **Description:** Permanently remove sensitive text, metadata, and pixel regions from the underlying file structure.
- **Inputs:** Single `.pdf` file + redaction coordinate boxes.
- **Output:** Sanitized `.pdf` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** **Security Critical:** Completely deletes vector glyphs and underlying image tiles; does NOT merely draw a black box on top.

### 30. Compare PDF (`compare-pdf`)
- **Category:** PDF Security
- **Description:** Side-by-side structural comparison and visual pixel difference analysis of two document revisions.
- **Inputs:** Two `.pdf` files.
- **Output:** Comparison report / marked-up diff `.pdf`.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `planned`
- **Acceptance Criteria:** Renders visual diff overlays (Green = Added, Red = Deleted) and highlights extracted text variations.

---

## 8. Category 7: PDF Intelligence (3 Tools)

### 31. AI Summarizer (`ai-summarizer`)
- **Category:** PDF Intelligence
- **Description:** Generate bulleted summaries, action points, and key takeaways from document contents.
- **Inputs:** Single `.pdf` file.
- **Output:** Structured JSON summary.
- **Mobile Feasibility:** `Feasible with Bundle` (On-device LiteRT / Gemini Nano).
- **Online Feasibility:** `Feasible Backend` (Gemini API with user consent).
- **Network Rule:** `Optional AI Consent`.
- **Status:** `planned`
- **Acceptance Criteria:** Explicit opt-in consent modal before any data is processed; zero training on customer documents.

### 32. Translate PDF (`translate-pdf`)
- **Category:** PDF Intelligence
- **Description:** Translate document text between languages while preserving original document layout and visual coordinates.
- **Inputs:** Single `.pdf` file + target language code.
- **Output:** Translated `.pdf` file.
- **Mobile Feasibility:** `Feasible with Bundle` (ML Kit On-Device Translation).
- **Online Feasibility:** `Feasible Backend` (Cloud Translation API).
- **Network Rule:** `Optional AI Consent`.
- **Status:** `planned`
- **Acceptance Criteria:** Embeds appropriate unicode fonts for target language scripts; preserves text frame coordinates.

### 33. PDF to Markdown (`pdf-to-markdown`)
- **Category:** PDF Intelligence
- **Description:** Extract structural text, headings, lists, tables, and code blocks into clean CommonMark Markdown.
- **Inputs:** Single `.pdf` file.
- **Output:** UTF-8 `.md` file.
- **Mobile Feasibility:** `Offline-Feasible`.
- **Online Feasibility:** `Feasible Backend`.
- **Network Rule:** `Strictly Offline` on mobile.
- **Status:** `under_evaluation`
- **Acceptance Criteria:** Reconstructs markdown headers (`#`, `##`), bullet lists, and standard table pipe formatting.
