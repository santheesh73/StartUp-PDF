# Startup-PDF — Phase 11 Pre-Implementation Audit
## PDF Editing, Forms & Document Intelligence

**Document ID:** AUD-PHASE-11-001  
**Project:** Startup-PDF  
**Target Phase:** Phase 11 of 14 — PDF Editing, Forms & Document Intelligence  
**Date:** 2026-11-11  
**Branch:** `feat/phase-11-editing-forms-intelligence`  

---

## 1. Existing Architecture Findings

Startup-PDF has progressed smoothly through Phases 1–10 with a cohesive, modular multi-platform architecture:
1. **Shared Product Contracts (`contracts/`):**
   - `contracts/tool-catalog.json` strictly defines 33 canonical tools across 8 categories.
   - `contracts/openapi.yaml` defines `/api/v1` REST contracts for tool discovery, file upload (`/files/upload`), asynchronous job creation (`/jobs`), status tracking (`/jobs/{job_id}`), result retrieval, and artifact download (`/jobs/{job_id}/download`).
   - Integrity validation scripts (`contracts/validate_catalog.py`, `scripts/validate_catalog.py`) enforce cross-platform synchronization across mobile, backend, website, and documentation.
2. **Backend Service (`backend/`):**
   - Built with Python 3.11+ / FastAPI, Pydantic v2, and pure-Python permissive libraries (`cryptography`, `Pillow`, standard library `zlib`, `re`).
   - Strictly adheres to a **Zero AGPLv3/GPL Copyleft Policy**, deliberately avoiding PyMuPDF (`fitz`), Ghostscript, or QPDF CLI wrappers.
   - `StandardPdfEngine` (`backend/app/engines/adapters/standard_engine.py`) implements structural ISO 32000-1 parsing, object tree rewriting, page rotation, reordering, removal, extraction, repair, encryption/decryption, structural stream redaction, and invisible OCR text layer injection (`3 Tr`).
   - `pdf_extractor.py` provides Flate decompression, font size extraction, literal/hex/TJ array string extraction, and Standard-14 typography normalization.
   - `OcrEngineAdapter` inspects vector text (`BT`/`ET`) vs image-only pages.
   - `PrivacySafeFormatter` prevents passwords/tokens/sensitive fields from being leaked in server logs.
3. **Mobile Application (`mobile/`):**
   - Built with Flutter (Dart 3.4+) and Riverpod (`flutter_riverpod`) using a zero-external-PDF-package pure-Dart ISO 32000-1 engine (`DartPdfEngine`, `PdfParser`, `PdfLexer`, `PdfWriter`, `PdfDocumentManipulator`) paired with pure-Dart `ImageDecoder` and `JpegEncoder`.
   - Fully offline local processing pipeline (`LocalFilePipeline`, `PdfProcessingService`) supporting 13 verified offline tools (Merge, Split, Remove, Extract, Organize, Compress, JPG to PDF, PDF to JPG, Rotate, Page Numbers, Watermark, Crop, Scan to PDF).
   - Preserves original files by cloning inputs into isolated scratch directories and verifying output documents by re-parsing before delivery.
4. **Website Workspace (`website/`):**
   - Built with Next.js 14 (App Router), TypeScript, Tailwind CSS, Zod, and Vitest.
   - Strongly typed `StartupPdfApiClient` connects to `/api/v1` with correlation IDs, idempotency keys, file validation (`validateToolFile`), and polling/cancellation lifecycles.
   - Interactive tool workspace (`WorkspaceView`) routes file selection, tool-specific settings panels, preflight confirmation, job lifecycle tracking, and download flows.

---

## 2. Capability Audit: Gaps vs Reusable Infrastructure

### A. PDF Content Editing (`edit-pdf`)
- **Current Status:** `planned` in `tool-catalog.json`; not yet implemented in `StandardPdfEngine`, `DartPdfEngine`, or `WorkspaceView`.
- **Reusable Infrastructure:**
  - *Backend:* `StandardPdfEngine._extract_objects` / `_serialize_pdf`, `StandardPdfEngine.inspect_pdf`, `conversion/image_pdf.py` (image XObject embedding), `security/ocr.py` (stream appending and `/Resources` `/Font` injection).
  - *Mobile:* `PdfDocumentManipulator` (already injects Helvetica `/Font` XObjects, `/ExtGState` alpha/opacity dictionaries, content streams, and DCT/JPEG image XObjects cleanly), `ImageDecoder` (inspects PNG/JPEG headers & dimensions), `JpegEncoder` (converts PNG/raw RGB to JPEG for DCTDecode streams).
  - *Website:* File upload endpoint already supports `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, and `.pdf` uploads via `/files/upload`.
- **Missing Functionality:**
  - Capability-aware distinction between native PDF text editing and overlay-based placement/annotation editing (so existing compiled PDF text isn't falsely claimed editable as reflowable Word paragraphs).
  - Operations schema & execution engine for:
    - Text addition/overlay (placement `(x, y)`, font size, color RGB/hex, alignment `left|center|right`, multiline wrapping).
    - Image insertion (PNG/JPEG upload/path, position, resize width/height, aspect ratio lock, opacity).
    - Shapes & Annotations: rectangles, lines, arrows, circles/ellipses (Bezier approximations in PDF paths or `/Circle`/`/Square` annotations), highlight/underline/strikeout annotations (`/Highlight`, `/Underline`, `/StrikeOut` + translucent streams), freehand ink drawing (`/Ink` / PDF curve path strokes `m` `l` `S`).
  - Page rotation coordinate normalization so overlays appear in intuitive visual coordinates regardless of page `/Rotate` attribute (0, 90, 180, 270) or `/MediaBox` offset.
  - Interactive UI + Undo/Redo history on both Mobile (`EditPdfScreen`) and Website (`EditPdfSettings` / visual canvas editor).

### B. PDF Forms (`pdf-forms`)
- **Current Status:** `planned` in `tool-catalog.json`; no AcroForm detection, filling, validation, or flattening exists on any platform.
- **Reusable Infrastructure:**
  - *Backend & Mobile Parsers:* Both Python `StandardPdfEngine` and Dart `PdfParser` parse PDF dictionaries, references, strings, names, arrays, and page `/Annots` arrays.
- **Missing Functionality:**
  - **AcroForm Inspection (`PdfFormService`):**
    - Detect Catalog `/AcroForm`, resolve `/Fields` hierarchy (supporting inherited `/FT`, `/T`, `/Ff`, `/V`, `/DV`, `/Opt` via `/Kids` traversal), and correlate `/Widget` annotations across pages to map page indices and bounding boxes (`/Rect`).
    - Detect dynamic `/XFA` streams in `/AcroForm` and flag honestly as unsupported XFA without crashing or faking completion.
    - Parse field types (`Tx` text, `Btn` checkbox/radio/pushbutton via `/Ff` bits 16/17, `Ch` dropdown/list via `/Ff` bit 18 combo flag, `Sig` signature widget), read-only bit (`Ff & 1`), required bit (`Ff & 2`), current value `/V`, default `/DV`, and option lists `/Opt`.
  - **Form Filling & Validation:**
    - Enforce read-only protection, required-field validation, and valid choice validation before writing.
    - Update `/V` (value strings or names like `/Yes`/`/Off`), checkbox appearance state (`/AS`), radio button group selection across kids widgets, and regenerate valid normal appearance streams (`/AP << /N ... >>`) so PDF viewers render updated field values reliably even without NeedsAppearances calculation.
    - Never log user-entered form field values (`PrivacySafeFormatter` and client memory handling).
  - **Explicit Form Flattening:**
    - Convert populated AcroForm field visual appearances directly into static page content streams, remove widget annotations from page `/Annots`, and strip `/AcroForm` / `/Fields` — ONLY when explicitly requested (`flatten=True`), never silently.
  - **UI & API Workflows:**
    - Mobile `PdfFormsScreen`, Backend `POST /api/v1/documents/forms/inspect` + `pdf-forms` job runner, Website `PdfFormsSettings` panel.

### C. Document Intelligence (Inspection, Page Analysis, Metadata Editing, Validation)
- **Current Status:** Basic page count, rotation, encryption flag, and shallow metadata exist in `PdfParser` (Mobile) and `inspect_pdf` / `OcrEngineAdapter.inspect_document` (Backend).
- **Reusable Infrastructure:**
  - `OcrEngineAdapter.inspect_document` (BT/ET detection).
  - `pdf_extractor.py` (stream decompression + text line extraction).
  - `PdfParser` (`PdfDocumentMetadata`, `PdfPageGeometry`).
- **Missing Functionality:**
  - **Deep Document Inspection (`PdfDocumentInspectionService`):**
    - Full metadata extraction (Title, Author, Subject, Keywords, Creator, Producer, CreationDate, ModDate).
    - PDF version, encryption state, file size, XFA detection, AcroForm field count.
    - Font discovery (Type1/TrueType/Type0 `/BaseFont` names across page resources).
    - Embedded image discovery (`/Subtype /Image` XObjects).
    - Annotation enumeration (`/Annots` subtypes excluding or categorized alongside widgets).
    - Page-by-page analysis: dimensions, effective rotated dimensions, rotation angle, extractable text availability, approximate extracted character/word count, image object count, annotation count, image-based / scanned heuristic (`hasText == False && hasImages == True`), OCR requirement indicator, clearly tagging detected vs heuristic fields.
  - **Metadata Editing (`PdfMetadataService`):**
    - Clean update of `/Title`, `/Author`, `/Subject`, `/Keywords` in the document `/Info` dictionary (creating one if absent and linking trailer `/Info`), preserving all unrelated metadata keys (e.g., `/Creator`, `/Producer`, `/CreationDate`), exporting a new PDF, and supporting post-export reinspection.
  - **Document Validation Service (`PdfValidationService`):**
    - Structural check suite verifying: non-empty bytes, valid `%PDF-` header, extractable indirect objects, resolvable `/Catalog` and `/Pages`, non-zero pages, strictly positive `/MediaBox` page dimensions, re-parseability after save, and preservation checks (form fields / annotations intact when non-destructive operations run). Distinguishes structural checks from full ISO PDF/A conformance suites.

---

## 3. Dependency & Licensing Verification

Startup-PDF preserves **100% permissive commercial licensing**:
- **Python Backend:** Pure Python standard library (`zlib`, `re`, `struct`, `json`, `math`, `io`), `cryptography` (Apache-2.0/BSD), `Pillow` (HPND/MIT), `FastAPI` (MIT), `Pydantic` (MIT). No PyMuPDF (`AGPLv3`), no `pdf2docx` (`GPLv3`), no `Ghostscript` (`AGPLv3`).
- **Flutter Mobile:** Pure Dart SDK + existing `flutter_riverpod` (MIT) and `go_router` (BSD-3-Clause). All new PDF editing, AcroForm parsing/filling/flattening, metadata editing, inspection, and validation modules will be implemented directly in pure Dart inside `mobile/lib/services/pdf/`, extending our existing ISO 32000-1 engine with zero external native binaries or copyleft packages.
- **Next.js Website:** React 18 (MIT), Next.js 14 (MIT), Tailwind CSS (MIT), Zod (MIT), Lucide icons (ISC). Interactive canvas/SVG preview overlay built natively with HTML5 Canvas/SVG and React state with zero external heavyweight canvas dependencies.

---

## 4. Risks & Compatibility Requirements

1. **Non-Overwriting Safety Invariant:** Originals must never be mutated in place. Mobile uses `LocalFilePipeline` working copies; Backend produces new job output files under isolated UUIDs; Website presents explicit download artifacts.
2. **XFA & Encrypted File Resilience:** Encrypted documents cannot have AcroForms silently modified or corrupted; engines detect `/Encrypt` and fail gracefully with `PdfPasswordRequiredError` (mobile) or HTTP 400/422 actionable error (backend). Dynamic XFA forms are explicitly flagged as unsupported rather than returning fake success.
3. **Coordinate Normalization on Rotated Pages:** Editing overlays placed in visual top-left or bottom-left UI space must map through inverse page rotation transforms when pages carry `/Rotate 90`, `180`, or `270`.
4. **Regression Safety:** Existing tests across contracts (`33 tools`), backend (`84 tests`), website (`90 tests`), and mobile (`138 tests`) must remain 100% green while expanding parity assertions for `edit-pdf` and `pdf-forms`.

---

## 5. Phased Execution Plan

1. **Shared Services & Backend Engine Layer (`backend/app/engines/intelligence/`, `editing/`, `forms/`):**
   - Implement `PdfDocumentInspectionService`, `PdfMetadataService`, `PdfValidationService`.
   - Implement `PdfEditingEngine` supporting text overlays, PNG/JPEG image embeds (preserving aspect ratio), shapes (rectangles, lines, arrows, ellipses), annotations (highlight, underline, strikeout, ink/freehand), coordinate normalization, and undoable operation lists.
   - Implement `PdfFormEngine` supporting AcroForm parsing (inherited properties, widgets, field types, flags, options, XFA detection), validation, filling + `/AP` stream generation, and explicit flattening.
   - Wire `edit-pdf`, `pdf-forms`, and metadata editing into `StandardPdfEngine`.
2. **Backend API Endpoints & Schemas (`/api/v1/documents/*`):**
   - Add `/api/v1/documents/inspect`, `/api/v1/documents/validate`, `/api/v1/documents/metadata`, `/api/v1/documents/forms/inspect`.
   - Update `contracts/openapi.yaml` and backend Pydantic schemas.
3. **Mobile Pure-Dart Engine & UI (`mobile/`):**
   - Add domain models for editing operations, form fields, detailed inspection, and validation.
   - Implement `PdfEditingService`, `PdfFormService`, `PdfDocumentInspectionService`, `PdfMetadataService`, `PdfValidationService` extending `DartPdfEngine` & `PdfDocumentManipulator` (including updating `EngineCapability` & `supportedToolIds` to include `edit-pdf` and `pdf-forms`).
   - Build `EditPdfScreen` (canvas preview, page selector, text/image/shape/annotation tools, undo/redo, export), `PdfFormsScreen` (auto-detect fields, typed controls, validation, explicit flatten toggle, export), and integrate full Document Intelligence / Metadata Editing / Validation into `DocumentViewerScreen`.
   - Update `app_router.dart` and `tool_catalog_data.dart`.
4. **Website Workspace (`website/`):**
   - Extend `StartupPdfApiClient` and Zod schemas for `/documents/inspect`, `/documents/validate`, `/documents/metadata`, `/documents/forms/inspect`.
   - Build `EditPdfWorkspace`, `PdfFormsWorkspace`, and `DocumentIntelligencePanel` integrated cleanly into `WorkspaceView`.
   - Update `website/lib/catalog.ts` capabilities cleanly.
5. **Catalog Synchronization, Testing & Documentation:**
   - Update `contracts/tool-catalog.json` (`edit-pdf` and `pdf-forms` -> `available`), `scripts/validate_catalog.py`, `docs/product/tool-inventory.md`, and cross-platform parity tests.
   - Author comprehensive test suites (backend, website, mobile) covering all required edge cases and run full regressions across Phases 1–10.
   - Write `docs/phase-11-implementation.md`, `docs/phase-11-test-report.md`, `docs/milestones/phase-11-report.md`, and update `docs/known-limitations.md`.
