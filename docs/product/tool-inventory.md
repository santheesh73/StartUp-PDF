# Canonical 33-Tool Product Inventory

**Document ID:** PROD-INV-001  
**Project:** Startup-PDF  
**Catalog Version:** 1.0.0  
**Phase:** 2 of 14 — Shared Product Contracts, Tool Catalog, Design System & API Boundaries  
**Last Updated:** 2026-10-18  

---

## 1. Overview & Canonical Integrity

This inventory is the product specification for all 33 tools supported by Startup-PDF across the Flutter mobile application, Next.js web application, and FastAPI processing service. It matches the machine-readable catalog at `contracts/tool-catalog.json` exactly.

### Integrity Rules
1. **Exactly 33 Tools:** Every tool has a unique kebab-case identifier (`id`), consistent display name (`name`), assigned category, valid route, and defined execution modes (`local`, `browser`, `server`, `hybrid`).
2. **Honest Statuses:** No tool is marked `available` or `implemented` before real engine adapters and end-to-end tests are in place. Tools are categorized as `in_development` (for prioritized engine spikes) or `planned`.
3. **Offline-First Contract:** Tools supporting `local` execution do not transmit document bytes to the backend when invoked within the mobile application.
4. **Preserve Originals:** Every tool defaults to non-destructive processing (`preservesOriginal: true`), creating an independent output artifact.

---

## 2. Category Summary (8 Product Categories)

| Category | Display Name | Tool Count | Tools |
|:---|:---|:---:|:---|
| `organize` | Organize PDF | 5 | Merge PDF, Split PDF, Remove Pages, Extract Pages, Organize/Reorder Pages |
| `optimize` | Optimize PDF | 2 | Compress PDF, Repair PDF |
| `convert-to-pdf` | Convert to PDF | 5 | JPG to PDF, Word to PDF, PowerPoint to PDF, Excel to PDF, HTML to PDF |
| `convert-from-pdf` | Convert from PDF | 5 | PDF to JPG, PDF to Word, PDF to PowerPoint, PDF to Excel, PDF to Markdown |
| `edit` | Edit PDF | 6 | Rotate PDF, Page Numbers, Watermark, Crop PDF, Edit PDF, PDF Forms |
| `security` | Security and document integrity | 6 | Unlock PDF, Protect PDF, Sign PDF, Redact PDF, Compare PDF, Convert PDF to PDF/A |
| `scan` | Scan and recognition | 2 | Scan to PDF, OCR PDF |
| `ai` | AI and language | 2 | AI Summarizer, Translate PDF |
| **Total** | | **33** | |

---

## 3. Comprehensive Tool Matrix

### 3.1 Organize PDF (5 Tools)

#### 1. Merge PDF (`merge-pdf`)
- **Route:** `/tools/merge-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf` (Multi-file batch)
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Multi-file input, page ordering, bookmark preservation
- **Limitations:** Encrypted inputs must be unlocked prior to merging.

#### 2. Split PDF (`split-pdf`)
- **Route:** `/tools/split-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/zip`, `.zip`, `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Range splitting, single-page burst, even-odd split
- **Limitations:** ZIP archive output must prevent directory traversal (ZipSlip).

#### 3. Remove Pages (`remove-pages`)
- **Route:** `/tools/remove-pages`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Page deletion, blank-page detection
- **Limitations:** Cannot delete all pages; at least one page must remain.

#### 4. Extract Pages (`extract-pages`)
- **Route:** `/tools/extract-pages`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Page extraction, custom ranges, non-contiguous selection
- **Limitations:** Selected indices must exist within document bounds.

#### 5. Organize/Reorder Pages (`organize-pages`)
- **Route:** `/tools/organize-pages`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** Visual reordering, duplicate page, interactive grid
- **Limitations:** High memory during thumbnail rendering requires strict cache bounds.

---

### 3.2 Optimize PDF (2 Tools)

#### 6. Compress PDF (`compress-pdf`)
- **Route:** `/tools/compress-pdf`
- **Execution Modes:** `local`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Image downsampling, stream deflation, font deduplication, compression presets
- **Limitations:** Extreme compression levels may reduce raster image clarity.

#### 7. Repair PDF (`repair-pdf`)
- **Route:** `/tools/repair-pdf`
- **Execution Modes:** `local`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** XRef table reconstruction, stream recovery, corrupt salvage
- **Limitations:** Completely truncated or zeroed byte streams cannot be recovered.

---

### 3.3 Convert to PDF (5 Tools)

#### 8. JPG to PDF (`jpg-to-pdf`)
- **Route:** `/tools/jpg-to-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Multi-image merge, auto-orientation, margin control, fit-to-page
- **Limitations:** High megapixel images require memory throttling.

#### 9. Word to PDF (`word-to-pdf`)
- **Route:** `/tools/word-to-pdf`
- **Execution Modes:** `server`
- **Inputs:** `.docx`, `.doc`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** Yes (server LibreOffice container)
- **Status:** `planned`
- **Capabilities:** DOCX parsing, typography layout, table formatting
- **Limitations:** Macro execution strictly prohibited; proprietary font substitution fallback.

#### 10. PowerPoint to PDF (`powerpoint-to-pdf`)
- **Route:** `/tools/powerpoint-to-pdf`
- **Execution Modes:** `server`
- **Inputs:** `.pptx`, `.ppt`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** Yes (server LibreOffice container)
- **Status:** `planned`
- **Capabilities:** Slide-to-page 1:1 mapping, aspect ratio preservation, vector shape rendering
- **Limitations:** Dynamic transitions and embedded audio/video omitted.

#### 11. Excel to PDF (`excel-to-pdf`)
- **Route:** `/tools/excel-to-pdf`
- **Execution Modes:** `server`
- **Inputs:** `.xlsx`, `.xls`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** Yes (server LibreOffice container)
- **Status:** `planned`
- **Capabilities:** Sheet selection, fit columns to page, gridline toggle
- **Limitations:** External DDE links and dynamic data queries blocked.

#### 12. HTML to PDF (`html-to-pdf`)
- **Route:** `/tools/html-to-pdf`
- **Execution Modes:** `server`
- **Inputs:** `.html`, `.htm`, `.zip`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** Yes (sandboxed headless Chromium)
- **Status:** `planned`
- **Capabilities:** CSS Paged Media, `@media print` rules, header/footer injection
- **Limitations:** Zero outbound SSRF requests; `file://` URIs strictly prohibited.

---

### 3.4 Convert from PDF (5 Tools)

#### 13. PDF to JPG (`pdf-to-jpg`)
- **Route:** `/tools/pdf-to-jpg`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/zip`, `.zip`, `image/jpeg`, `.jpg`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** DPI selection (72, 150, 300), format selection, page range rendering
- **Limitations:** Extremely high DPI on large documents requires chunked rendering.

#### 14. PDF to Word (`pdf-to-word`)
- **Route:** `/tools/pdf-to-word`
- **Execution Modes:** `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `.docx`
- **Network Required:** Yes
- **Status:** `planned`
- **Capabilities:** Text flow reconstruction, table detection, font mapping
- **Limitations:** Scanned PDFs require OCR preprocessing before structural reconstruction.

#### 15. PDF to PowerPoint (`pdf-to-powerpoint`)
- **Route:** `/tools/pdf-to-powerpoint`
- **Execution Modes:** `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `.pptx`
- **Network Required:** Yes
- **Status:** `planned`
- **Capabilities:** Slide generation, image extraction, text box positioning
- **Limitations:** Complex vector backgrounds rasterized to preserve visual fidelity.

#### 16. PDF to Excel (`pdf-to-excel`)
- **Route:** `/tools/pdf-to-excel`
- **Execution Modes:** `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `.xlsx`
- **Network Required:** Yes
- **Status:** `planned`
- **Capabilities:** Table detection, cell boundary parsing, numeric type inference
- **Limitations:** Borderless tables require heuristic column boundary hints.

#### 17. PDF to Markdown (`pdf-to-markdown`)
- **Route:** `/tools/pdf-to-markdown`
- **Execution Modes:** `local`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `text/markdown`, `.md`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Header hierarchy detection, table pipe formatting, list indentation
- **Limitations:** Multi-column academic layouts require reading-order disambiguation.

---

### 3.5 Edit PDF (6 Tools)

#### 18. Rotate PDF (`rotate-pdf`)
- **Route:** `/tools/rotate-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** 90/180/270 degree rotation, page-specific rotation, metadata update
- **Limitations:** Non-orthogonal rotation angles not supported by PDF `/Rotate`.

#### 19. Page Numbers (`page-numbers`)
- **Route:** `/tools/page-numbers`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** Format patterns (e.g. "Page {n} of {total}"), position alignment, font controls
- **Limitations:** Wide margins may overlap edge vector graphics.

#### 20. Watermark (`watermark`)
- **Route:** `/tools/watermark`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Text watermark, image watermark, opacity slider, diagonal angle, foreground/background layer
- **Limitations:** Opaque overlays without alpha transparency obscure document text.

#### 21. Crop PDF (`crop-pdf`)
- **Route:** `/tools/crop-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** Visual bounding-box crop, margin trimming, batch page crop
- **Limitations:** Content outside `/CropBox` remains in PDF object stream unless sanitized.

#### 22. Edit PDF (`edit-pdf`)
- **Route:** `/tools/edit-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** Freehand pen, text callouts, shapes (rectangle, ellipse), highlighter, undo/redo
- **Limitations:** Native body text reflow editing requires specialized font reconstruction.

#### 23. PDF Forms (`pdf-forms`)
- **Route:** `/tools/pdf-forms`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** Fill AcroForms, export field values, flatten form fields
- **Limitations:** Proprietary dynamic Adobe XFA forms have limited open-source support.

---

### 3.6 Security and Document Integrity (6 Tools)

#### 24. Unlock PDF (`unlock-pdf`)
- **Route:** `/tools/unlock-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Passphrase input, permission restriction removal, decryption
- **Limitations:** Passwords are never logged or stored; cannot decrypt without valid password.

#### 25. Protect PDF (`protect-pdf`)
- **Route:** `/tools/protect-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** AES-256 standard encryption, separate user/owner passwords, granular permissions
- **Limitations:** Forgotten passwords cannot be recovered.

#### 26. Sign PDF (`sign-pdf`)
- **Route:** `/tools/sign-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Handwritten visual signature stamp, cryptographic PAdES digital signatures, certificate validation
- **Limitations:** Private signing keys remain strictly in local storage or client memory.

#### 27. Redact PDF (`redact-pdf`)
- **Route:** `/tools/redact-pdf`
- **Execution Modes:** `local`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** True vector content purge, metadata sanitization, regex search & redact
- **Limitations:** Redaction is mathematically irreversible; source data is permanently deleted.

#### 28. Compare PDF (`compare-pdf`)
- **Route:** `/tools/compare-pdf`
- **Execution Modes:** `local`, `browser`, `server`
- **Inputs:** `application/pdf`, `.pdf` (2 files)
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** Visual pixel difference, structural text comparison, side-by-side synchronized scroll
- **Limitations:** Dual document memory footprint during rendering.

#### 29. Convert PDF to PDF/A (`pdf-to-pdfa`)
- **Route:** `/tools/pdf-to-pdfa`
- **Execution Modes:** `local`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** PDF/A-1b, PDF/A-2b compliance, ICC color profile embedding, font glyph enforcement
- **Limitations:** Interactive scripts and un-embedded proprietary fonts are stripped.

---

### 3.7 Scan and Recognition (2 Tools)

#### 30. Scan to PDF (`scan-to-pdf`)
- **Route:** `/tools/scan-to-pdf`
- **Execution Modes:** `local`
- **Inputs:** `.jpg`, `.png`, `.heic` (camera frames)
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `planned`
- **Capabilities:** Camera capture, quadrilateral perspective correction, binarization/clean filters, multi-page scan
- **Limitations:** Requires device camera hardware and user permission.

#### 31. OCR PDF (`ocr-pdf`)
- **Route:** `/tools/ocr-pdf`
- **Execution Modes:** `local`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No
- **Status:** `in_development`
- **Capabilities:** Searchable invisible text layer, multi-language recognition, coordinate alignment
- **Limitations:** Large language model files downloaded on demand; high CPU utilization.

---

### 3.8 AI and Language (2 Tools)

#### 32. AI Summarizer (`ai-summarizer`)
- **Route:** `/tools/ai-summarizer`
- **Execution Modes:** `local`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/json`, `.json`, `text/plain`, `.txt`
- **Network Required:** No on-device (LiteRT/Nano); Yes for cloud fallback
- **Status:** `planned`
- **Capabilities:** Executive summary generation, key takeaways bullet points, Q&A extraction
- **Limitations:** Explicit user consent dialog required before sending any document text off-device.

#### 33. Translate PDF (`translate-pdf`)
- **Route:** `/tools/translate-pdf`
- **Execution Modes:** `local`, `server`
- **Inputs:** `application/pdf`, `.pdf`
- **Outputs:** `application/pdf`, `.pdf`
- **Network Required:** No on-device (ML Kit Translation); Yes for cloud fallback
- **Status:** `planned`
- **Capabilities:** Document translation, layout coordinate preservation, font glyph fallback
- **Limitations:** Explicit consent dialog required before cloud translation.
