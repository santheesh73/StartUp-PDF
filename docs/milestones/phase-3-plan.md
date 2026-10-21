# Startup-PDF — Phase 3 Implementation Plan
## Flutter Mobile PDF Engine Foundation, Local File Pipeline & Verified Processing

**Document ID:** MLS-PLN-003  
**Project:** Startup-PDF  
**Phase:** 3 of 14  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Engineering Team

---

## 1. Objectives

1. Build the foundational mobile PDF-processing subsystem for Startup-PDF.
2. Deliver a maintainable, typed PDF engine abstraction independent of the online backend.
3. Implement a secure, privacy-preserving local file pipeline with path traversal defense, magic byte validation, non-destructive source handling, and guaranteed temporary artifact cleanup.
4. Implement genuine ISO 32000-1 PDF document inspection and real processing capabilities (merge, split, extract, remove, rotate).
5. Enforce deep output validation (re-opening and parsing generated output to verify structure, header, and page count).
6. Create an automated test suite across domain models, engine integration, file handling, cancellation, and UI widgets.

---

## 2. Deliverables Breakdown

### 2.1 Domain Layer (`mobile/lib/domain/`)
- `PdfDocumentReference`, `PdfDocumentMetadata`, `PdfPageGeometry`, `PdfDocumentInfo` in `models/pdf_document.dart`.
- `ValidatedPageRange` in `models/page_range.dart` with 0-based internal indexing, 1-based display, expression parsing ("1-5", "odd", "even", "all"), bounds checking, and removal validation.
- `EngineCapability` and `EngineCapabilityReport` in `models/engine_capabilities.dart`.
- `ProcessingProgressContract` in `models/processing_progress.dart` (enforcing honest indeterminate vs determinate reporting).
- `PdfOperationType`, `PdfOperationRequest`, `PdfOperationResult`, `OutputArtifact` in `models/pdf_operation.dart`.
- Expanded `AppError` hierarchy in `core/errors/app_error.dart` distinguishing all required failure conditions.

### 2.2 Low-Level Pure Dart PDF Engine (`mobile/lib/services/pdf/`)
- Abstract `PdfEngine` interface in `services/pdf/pdf_engine.dart`.
- AST models `PdfObject`, `PdfName`, `PdfNumber`, `PdfString`, `PdfArray`, `PdfDictionary`, `PdfIndirectRef`, `PdfIndirectObject`, `PdfStream` in `services/pdf/parser/pdf_types.dart`.
- ISO 32000-1 tokenizer `PdfLexer` in `services/pdf/parser/pdf_lexer.dart`.
- Parser `PdfParser` in `services/pdf/parser/pdf_parser.dart` resolving cross-reference offsets, trailer, catalog, page tree, and metadata.
- Serializer `PdfWriter` in `services/pdf/parser/pdf_writer.dart` writing valid ISO 32000 binary streams with cross-reference tables and trailers.
- Manipulator `PdfDocumentManipulator` in `services/pdf/parser/pdf_document_manipulator.dart` executing merge, extract, remove, and rotate operations.
- Concrete engine adapter `DartPdfEngine` in `services/pdf/adapters/dart_pdf_engine.dart`.
- Updated baseline `UnimplementedPdfEngine` in `services/pdf/adapters/unimplemented_pdf_engine.dart`.

### 2.3 Local File Pipeline & Processing Orchestration (`mobile/lib/services/`)
- `LocalFilePipeline` in `services/files/local_file_pipeline.dart` handling validation, sanitization, isolated working copy scratch creation, collision-free output paths, and guaranteed scratch purging.
- `CancellationToken` in `services/processing/cancellation_token.dart` for cooperative operation cancellation.
- `PdfProcessingService` in `services/processing/pdf_processing_service.dart` orchestrating input validation, scratch isolation, engine execution, output validation, and cleanup.

### 2.4 Application & UI Integration (`mobile/lib/features/`)
- Riverpod providers in `features/documents/document_providers.dart`.
- `DocumentViewerScreen` in `features/viewer/document_viewer_screen.dart` providing document inspection, metadata display, page geometry preview, page navigation, and action buttons for local operations.
- AppRouter route `/viewer` in `app/router/app_router.dart`.
- Updated `HomeScreen` in `features/home/home_screen.dart` linking to viewer workspace.

### 2.5 Automated Testing Suite (`mobile/test/`)
- Deterministic fixture generator in `test/fixtures/sample_pdfs.dart`.
- Unit tests: `test/domain/page_range_test.dart`, `test/domain/engine_capabilities_test.dart`.
- Parser tests: `test/services/pdf_parser_test.dart`.
- Engine integration tests: `test/services/dart_pdf_engine_test.dart`.
- File pipeline tests: `test/services/local_file_pipeline_test.dart`.
- Cancellation tests: `test/services/cancellation_test.dart`.
- UI Widget tests: `test/features/viewer_screen_test.dart`.

### 2.6 Technical Documentation (`docs/`)
- `docs/milestones/phase-3-plan.md`
- `docs/milestones/phase-3-report.md`
- `docs/engineering/pdf-engine-decision.md`
- `docs/engineering/mobile-pdf-pipeline.md`
- `docs/engineering/mobile-pdf-testing.md`
- `docs/security/local-document-handling.md`
