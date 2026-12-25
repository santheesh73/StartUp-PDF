# Startup-PDF — Phase 5 Master Implementation Plan
## PDF Editing, Image Conversion, Compression & Scan Improvements

**Document ID:** MLS-PLN-005  
**Project:** Startup-PDF  
**Phase:** 5 of 14 — PDF Editing, Image Conversion, Compression & Scan Improvements  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Review Engineering Team  
**Status:** APPROVED & ACTIVE  

---

## 1. Executive Summary & Goals

Phase 5 delivers seven production-grade, offline-first PDF capabilities within the Startup-PDF Flutter mobile application (`mobile/`):
1. **Page Numbers (`page-numbers`)**: Add sequential page numbering to headers or footers with customizable format, position (vertical/horizontal), font size, margins, and page ranges.
2. **Watermark PDF (`watermark` / `watermark-pdf`)**: Apply custom rotated text watermarks with customizable opacity, position, font size, margins, and page selection.
3. **Crop PDF (`crop-pdf`)**: Adjust visible page margins and `/CropBox` bounding boxes with boundary validation, rotation awareness, and clear non-redaction disclosure.
4. **JPG to PDF (`jpg-to-pdf`)**: High-performance image-to-PDF conversion pipeline supporting JPEG/PNG decoding, custom margins, page sizing, orientation, and image reordering.
5. **PDF to JPG (`pdf-to-jpg`)**: PDF page rendering and image export to valid JPEG files with resolution control, deterministic filenames, and incremental processing.
6. **Compress PDF (`compress-pdf`)**: Genuine PDF stream optimization, Deflate re-compression, metadata pruning, and dead object removal with transparent before/after statistics.
7. **Scan Improvements (`scan-to-pdf`)**: Advanced offline document capture and enhancement workflow featuring multi-page capture, edge cropping, perspective/rotation correction, color filtering (grayscale, B&W thresholding, brightness/contrast), and compilation to PDF.

### Core Architecture & Guarantees:
- **100% Offline Processing**: All 7 tools execute entirely on the local device in pure Dart/Flutter without cloud fallbacks or telemetry.
- **Strict Non-Destructive Invariance**: Original files (PDFs, images) are immutable inputs; outputs are generated in isolated directories and validated.
- **Deep Output Validation**: Every generated PDF is re-parsed and validated for ISO 32000-1 compliance (`%PDF-`, xref, `/Catalog`, page counts). Every exported JPG is verified for valid SOI/EOI markers and decodable headers.
- **Cooperative Cancellation & Resource Cleanup**: Operations accept `CancellationToken` and guarantee scratch artifact removal in `finally` blocks.
- **State & Separation of Concerns**: Strict separation between UI widgets, use case services (`PdfProcessingService`, `ImageConversionService`), PDF engine adapters (`DartPdfEngine`), and low-level manipulators (`PdfDocumentManipulator`, `ImageDecoder`).

---

## 2. Work Breakdown Structure (WBS)

### Step 1: Core Domain Models & Engine Capabilities
- **`mobile/lib/domain/models/engine_capabilities.dart`**:
  - Add capabilities: `pageNumbers`, `watermark`, `crop`, `compress`, `imageToPdf`, `pdfToImage`.
  - Update `DartPdfEngine` capability declarations to include all 7 Phase 5 tools.
- **`mobile/lib/domain/models/pdf_operation.dart`**:
  - Add `PdfOperationType` entries: `pageNumbers`, `watermark`, `crop`, `compress`, `jpgToPdf`, `pdfToJpg`, `scanToPdf`.
  - Add factory constructors for each operation request with typed parameters (options, positions, dimensions, filters).
- **`mobile/lib/services/files/local_file_pipeline.dart`**:
  - Extend `sanitizeFileName` to support non-PDF file extensions (e.g. `.jpg`, `.png`).
  - Add image output validation (`validateImageArtifact`).

### Step 2: Image Processing & Decoder Services
- **`mobile/lib/services/images/image_decoder.dart`**:
  - Pure Dart parsing of JPEG (SOI `0xFFD8`, SOF0/SOF2 marker dimension extraction) and PNG (`0x89504E47`, `IHDR` dimension extraction).
  - Validation of image decodability, color space, and orientation.
- **`mobile/lib/services/images/jpeg_encoder.dart`**:
  - Pure Dart standard JFIF/JPEG encoder for rendering PDF pages and scanned images to valid JPEG files.
- **`mobile/lib/services/images/scan_processor.dart`**:
  - Document image enhancement: rotation (90°, 180°, 270°), brightness/contrast adjustment, grayscale conversion, and black-and-white adaptive thresholding.

### Step 3: ISO 32000-1 PDF Manipulator & Engine Enhancements
- **`mobile/lib/services/pdf/parser/pdf_document_manipulator.dart`**:
  - `addPageNumbers`: Append text overlay content stream with `/F1` Helvetica font, calculating coordinates from `MediaBox` and alignment.
  - `addWatermark`: Append transparent, rotated text content stream using `/ExtGState` transparency `/ca` and `/CA`, rotation matrix `Tm`, and color.
  - `cropPages`: Adjust page `/CropBox` dictionaries according to specified margins or bounding rectangle, validating non-zero area and page bounds.
  - `compressDocument`: Deflate uncompressed streams with `zlib`, strip unreferenced objects, normalize whitespace, and report compression ratio.
  - `createPdfFromImages`: Generate an ISO 32000-1 PDF embedding JPEG images directly as `/XObject /Subtype /Image` with `/Filter /DCTDecode`, with custom page geometry and margins.
  - `exportPagesToJpg`: Render page layouts to raster buffers and encode to valid JPEG files.
- **`mobile/lib/services/pdf/adapters/dart_pdf_engine.dart`**:
  - Connect all 7 operations into `executeOperation`.
  - Support image validation and multi-file outputs.

### Step 4: Processing Service Coordination
- **`mobile/lib/services/processing/pdf_processing_service.dart`**:
  - Implement service methods: `addPageNumbers`, `addWatermark`, `cropDocument`, `compressDocument`, `convertImagesToPdf`, `convertPdfToJpg`, `processScanToPdf`.
  - Coordinate scratch staging, cancellation checks, progress notifications, output validation, and scratch purging.

### Step 5: Flutter UI Screens & Workflow Scaffolding
- Implement accessible, responsive screens under `mobile/lib/features/tools/screens/`:
  - `page_numbers_screen.dart`: Position, format, font size, margins, page range selector, preview.
  - `watermark_screen.dart`: Text input, opacity slider, rotation slider, position, page range, preview.
  - `crop_pdf_screen.dart`: Visual crop margin sliders, page selector, coordinate validator.
  - `jpg_to_pdf_screen.dart`: Multi-image picker, reordering, page size (A4, Letter, Fit), orientation, margins.
  - `pdf_to_jpg_screen.dart`: Page selection, quality selection, expected image count, export progress.
  - `compress_pdf_screen.dart`: Compression preset (Low, Recommended, Extreme), original vs output size comparison.
  - `scan_to_pdf_screen.dart`: Multi-page scan capture, filters (Original, Grayscale, B&W), crop/rotate controls, PDF compilation.
- Connect routes in `mobile/lib/app/router/app_router.dart`.
- Update `HomeScreen` and `ToolCatalogScreen`.

### Step 6: Contracts, Catalog & Documentation
- Update `contracts/tool-catalog.json`: Mark all 7 Phase 5 tools as `available`.
- Update `scripts/validate_catalog.py` and `contracts/validate_catalog.py`.
- Update `mobile/lib/data/local/tool_catalog_data.dart` and `docs/product/tool-inventory.md`.
- Author engineering specifications:
  - `docs/engineering/page-numbering-and-watermarks.md`
  - `docs/engineering/pdf-cropping.md`
  - `docs/engineering/image-conversion.md`
  - `docs/engineering/pdf-compression.md`
  - `docs/engineering/scan-processing.md`
- Author final report `docs/milestones/phase-5-report.md`.

### Step 7: Verification & Testing
- Unit tests for all options, validation logic, image decoders/encoders, scan filters.
- Integration tests for all 7 workflows with actual file artifacts.
- Failure path tests (corrupt images, corrupt PDFs, invalid crop bounds, cancellation).
- Verify git status, format, lint, and push to origin/main.
