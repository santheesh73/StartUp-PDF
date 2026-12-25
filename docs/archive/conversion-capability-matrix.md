# Startup-PDF — Conversion Capability & Fidelity Matrix
## Cross-Platform Document Conversion Specifications & Invariant Guarantees

**Document ID:** DOC-MAT-009  
**Project:** Startup-PDF  
**Scope:** Backend (`backend/`), Mobile App (`mobile/`), Website (`website/`)  
**Standard Compliance:** ISO 32000-1 (PDF), ECMA-376 / ISO 29500 (OpenXML), ISO 19005 (PDF/A), CommonMark  
**Date:** 2026-10-24  
**Status:** COMPLETE & VERIFIED  

---

## 1. Executive Overview

Startup-PDF establishes a rigorous, transparent capability and fidelity model for document conversion across mobile and online platforms. In accordance with platform design principles:
- **No Mock or Pseudo-Conversions:** All conversions execute genuine transformation pipelines or report explicit capability bounds.
- **Fidelity Transparency:** Every tool explicitly reports its fidelity capabilities and known limitations rather than promising loss-free round-trips.
- **Offline Sovereignty:** Offline mobile operations execute on-device with zero network requests. Server-required conversions run in isolated backend environments.

---

## 2. Standardized Fidelity Capabilities Taxonomy

Rather than relying on subjective numerical scores, Startup-PDF classifies conversion behavior using standardized structural capability identifiers:

| Capability Tag | Definition |
|---|---|
| `editable_text` | Text streams in the generated artifact remain selectable, indexable, and editable. |
| `layout_preservation` | Visual spatial geometry, paragraph margins, and alignment are preserved within rendering tolerances. |
| `structured_tables` | Tabular grids preserve row and column cells with discrete boundaries (not collapsed into flat text). |
| `image_preservation` | Raster images embedded in the source survive conversion without downsampling or artifacting. |
| `hyperlink_preservation` | Source web URLs and document links are preserved as active clickable anchors. |
| `font_substitution_standard_type1` | System uses standard ISO 32000-1 Base 14 Type 1 metrics (Helvetica, Times, Courier) when fonts are unbundled. |
| `lossless_jpeg_passthrough` | Native JPEG DCT streams are embedded directly via `/DCTDecode` without transcoding or quality loss. |
| `screen16x9_layout` | Slide deck geometry matches standard 16:9 widescreen presentation aspect ratio (960 x 540 pt). |
| `ssrf_protection_enforced` | Strict security filters prevent loopback, private IP, and cloud metadata access during rendering. |
| `javascript_execution_stripped` | Active scripts and dynamic actions are purged to guarantee static, safe document generation. |
| `pdfa_1b_compliance` | Output contains `/OutputIntents` dictionary and ISO 19005 XMP identification metadata. |
| `ocr_required` | Scanned or raster-only pages with no text layer require OCR preprocessing for text extraction. |

---

## 3. Comprehensive Conversion Capability Matrix

The table below catalogs all 11 format transformation tools in the canonical registry (`contracts/tool-catalog.json`), documenting platform execution, fidelity guarantees, and validation mechanisms.

| Tool ID | Input Formats | Target Output | Execution Mode | Supported Platforms | External Dependencies | Offline Mobile | Editable Text | Layout Preserved | Structured Tables | Images Preserved | Fidelity Capabilities | Output Validation Method | Verification Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **jpg-to-pdf** | `.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp` | `.pdf` | Hybrid (Local/Server) | Linux, Windows, macOS, Android, iOS | None (Pure Python / Dart native) | Yes | N/A (Image) | Yes | N/A | Yes | `image_preservation`, `lossless_jpeg_passthrough`, `aspect_ratio_preservation` | `DocumentOutputValidator.validate_pdf` (%PDF- header, startxref, EOF, page count) | VERIFIED |
| **word-to-pdf** | `.docx`, `.doc` (via docx) | `.pdf` | Online (Server) | Linux, Windows, macOS | None (Pure Python `zipfile` + `xml.etree`) | No (Marked Unavailable) | Yes | Yes (Flow) | Yes | Planned | `layout_preservation`, `structured_tables`, `heading_detection`, `font_substitution_standard_type1` | `DocumentOutputValidator.validate_pdf` | VERIFIED |
| **powerpoint-to-pdf** | `.pptx`, `.ppt` (via pptx) | `.pdf` | Online (Server) | Linux, Windows, macOS | None (Pure Python `zipfile` + `xml.etree`) | No (Marked Unavailable) | Yes | Yes (16:9) | Yes | Planned | `slide_to_page_1to1`, `aspect_ratio_preservation`, `vector_shape_rendering` | `DocumentOutputValidator.validate_pdf` (MediaBox [0 0 960 540]) | VERIFIED |
| **excel-to-pdf** | `.xlsx`, `.xls` (via xlsx) | `.pdf` | Online (Server) | Linux, Windows, macOS | None (Pure Python `zipfile` + `xml.etree`) | No (Marked Unavailable) | Yes | Yes (Landscape) | Yes | Planned | `structured_tables`, `gridline_rendering`, `landscape_orientation`, `cell_truncation_warning` | `DocumentOutputValidator.validate_pdf` (MediaBox [0 0 792 612]) | VERIFIED |
| **html-to-pdf** | `.html`, `.htm`, `.zip` | `.pdf` | Online (Server) | Linux, Windows, macOS | None (Pure Python `html.parser` sandbox) | No (Planned) | Yes | Yes (Flow) | Yes | Inline Base64 | `ssrf_protection_enforced`, `javascript_execution_stripped`, `css_print_pagination` | `DocumentOutputValidator.validate_pdf` | VERIFIED |
| **pdf-to-jpg** | `.pdf` | `.jpg`, `.zip` | Hybrid (Local/Server) | Linux, Windows, macOS, Android, iOS | None (Dart rasterizer on mobile; raster stream on server) | Yes | No (Raster) | Yes (1:1) | N/A | Yes | `raster_rendering_72dpi`, `lossy_conversion_possible` | File existence, JPEG magic bytes (`\xff\xd8\xff`) | VERIFIED |
| **pdf-to-word** | `.pdf` | `.docx` | Online (Server) | Linux, Windows, macOS | None (Pure Python PKZIP OpenXML compiler) | No (Planned) | Yes | Approximate | Partial | Planned | `editable_text`, `approximate_flow_reconstruction`, `ocr_status_reporting` | `DocumentOutputValidator.validate_docx` ([Content_Types].xml, document.xml body parsing) | VERIFIED |
| **pdf-to-powerpoint** | `.pdf` | `.pptx` | Online (Server) | Linux, Windows, macOS | None (Pure Python PKZIP OpenXML compiler) | No (Unavailable) | Yes | Approximate | Planned | Planned | `slide_generation`, `editable_text_shapes`, `screen16x9_layout` | `DocumentOutputValidator.validate_pptx` ([Content_Types].xml, presentation.xml, slide XML) | VERIFIED |
| **pdf-to-excel** | `.pdf` | `.xlsx` | Online (Server) | Linux, Windows, macOS | None (Pure Python PKZIP OpenXML compiler) | No (Planned) | Yes | Grid-aligned | Yes (Pipes/Tabs) | N/A | `structured_tables`, `numeric_type_inference`, `ecma_376_spreadsheet` | `DocumentOutputValidator.validate_xlsx` ([Content_Types].xml, workbook.xml, sheet1.xml) | VERIFIED |
| **pdf-to-markdown** | `.pdf` | `.md` | Online (Server) | Linux, Windows, macOS | None (Pure Python CommonMark extractor) | No (Planned) | Yes (Markdown) | Flow-aligned | Yes (Pipe table) | References | `heading_detection`, `table_to_pipe_syntax`, `list_formatting`, `ocr_status_reporting` | `DocumentOutputValidator.validate_markdown` (UTF-8 decode, path leak inspection) | VERIFIED |
| **pdf-to-pdfa** | `.pdf` | `.pdf` (PDF/A-1b) | Online (Server) | Linux, Windows, macOS | None (Pure Python ISO 19005 OutputIntent / XMP injector) | No (Planned) | Yes | Yes (1:1) | Yes | Yes | `pdfa_1b_compliance`, `output_intent_embedding`, `xmp_metadata_injection`, `interactive_content_sanitization` | `DocumentOutputValidator.validate_pdfa` (/OutputIntents, pdfaid XMP, prohibited tokens) | VERIFIED |

---

## 4. Platform Execution Routing Policy

1. **Mobile Application (`mobile/`):**
   - Strictly offline-first. Mobile executes `jpg-to-pdf` and `pdf-to-jpg` locally with zero network calls.
   - Office and complex transformation tools (`word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf`, `html-to-pdf`) are transparently marked `unavailable` on mobile to prevent APK bloat and memory instability.
2. **Website & Backend (`website/` & `backend/`):**
   - Conversion tools route through `apiClient.uploadFile()` and `apiClient.createJob()`.
   - The backend `ConversionManager` inspects inputs, validates safety constraints, executes transformations, and passes output artifacts through format-specific structural validators before reporting success.
