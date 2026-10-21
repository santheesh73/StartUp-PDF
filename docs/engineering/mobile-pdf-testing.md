# Mobile PDF Testing Strategy & Verification Record

**Document ID:** ARCH-MPT-001  
**Project:** Startup-PDF  
**Phase:** 3 of 14  
**Author:** Antigravity QA Automation & Security Engineering Team

---

## 1. Overview & Testing Philosophy

Phase 3 introduces automated, comprehensive test suites covering all levels of the mobile PDF processing architecture:
1. **Domain Model Unit Tests:** Validating mathematical page index boundaries, 0-based vs 1-based conversions, range parsing, removal guards, and capability reports.
2. **Low-Level Parser Unit Tests:** Validating lexical tokenization of ISO 32000 constructs, cross-reference discovery, indirect object resolution, and encryption detection.
3. **Engine Integration Tests:** Executing genuine file-based operations (merge, split, extract, remove, rotate) using deterministic fixtures and verifying outputs through re-parsing.
4. **File Pipeline & Security Tests:** Verifying path traversal defenses, filename sanitization, isolated scratch copies, non-destructive source handling, and scratch purging.
5. **Cancellation & Orchestration Tests:** Verifying cooperative cancellation tokens and scratch directory cleanup.
6. **UI Component & Widget Tests:** Verifying document inspection empty states, sample fixture loading, metadata cards, page navigation, and action buttons.

---

## 2. Test Fixture Strategy

To avoid committing copyrighted, sensitive, or large binary files to the repository, test fixtures are programmatically generated via `SamplePdfFixtures` (`mobile/test/fixtures/sample_pdfs.dart`):
- `createSinglePagePdf({title, width, height})`: Generates valid ISO 32000-1 single-page document.
- `createMultiPagePdf(count, {title, author, pageGeometries})`: Generates valid multi-page document with customizable page dimensions (Letter, A4, Landscape, Portrait) and rotation angles.
- `createEncryptedPdfStub()`: Generates valid document containing `/Encrypt` dictionary to test honest password protection detection.
- `createCorruptBytes()`: Generates invalid non-PDF byte stream lacking `%PDF-` signature.

---

## 3. Comprehensive Test Matrix

| Category | Test File | Target Under Test | Tested Scenarios |
| :--- | :--- | :--- | :--- |
| **Domain** | `test/domain/page_range_test.dart` | `ValidatedPageRange` | Single page, ranges ("1-5"), mixed lists ("1, 3, 5-7"), reversed bounds ("5-2"), keywords ("all", "odd", "even"), bounds overflow, negative numbers, all-pages removal rejection, `toDisplayString()`. |
| **Domain** | `test/domain/engine_capabilities_test.dart` | `EngineCapabilityReport`, `DartPdfEngine` | Tool support verification, unsupported tool rejections, documented reasons for deferred tools, capability enum matching. |
| **Parser** | `test/services/pdf_parser_test.dart` | `PdfLexer`, `PdfParser` | Literals, names, numbers, strings, comments, nested dicts/arrays, single/multi-page parsing, geometry extraction, encrypted stub rejection, corrupt file rejection. |
| **Engine** | `test/services/dart_pdf_engine_test.dart` | `DartPdfEngine` | Document inspection on disk, merge 2 docs (2+3=5 pages), extract pages (1,3,5 of 5 = 3 pages), remove pages (2,4 of 4 = 2 pages), remove all pages rejection, rotate 90°, output validation, unsupported tool error. |
| **Pipeline** | `test/services/local_file_pipeline_test.dart` | `LocalFilePipeline` | Filename sanitization, path traversal (`../../etc/passwd`), invalid chars, max size check, empty file rejection, magic byte check, working copy isolation, safe output collisions, cleanup of scratch without deleting source. |
| **Processing** | `test/services/cancellation_test.dart` | `CancellationToken`, `PdfProcessingService` | Cancellation state and callbacks, pre-cancelled execution rejection, scratch folder cleanup on cancellation and on success. |
| **UI Widget** | `test/features/viewer_screen_test.dart` | `DocumentViewerScreen` | Empty state rendering, fixture loading trigger, metadata display, page inspector card, navigation buttons, offline tool buttons. |

---

## 4. Edge Cases Explicitly Tested

1. **Zero-Byte File:** Rejected immediately with `PdfCorruptedError` before allocating parser buffers.
2. **Missing `%PDF-` Signature:** Rejected with `PdfCorruptedError` during magic byte inspection.
3. **File Exceeding 100 MB:** Rejected with `InvalidInputError` during file pipeline ingress.
4. **Non-Existent Path:** Handled gracefully with `FileSystemError` without crashing.
5. **Password Encrypted Document:** Identified honestly via `/Encrypt` dictionary; returns typed `PdfPasswordRequiredError`.
6. **Attempting to Delete All Pages:** In `remove-pages`, deleting all pages in a document violates ISO 32000 structure; rejected with `InvalidInputError`.
7. **Reversed Page Range (`5-2`):** Automatically normalized to `2-5` with deduplicated indices.
8. **Path Traversal Attack (`../../etc/passwd`):** Sanitized to safe filename `passwd.pdf` within local scratch space.
9. **Output Filename Collision:** Appends incrementing suffix `_1.pdf` without overwriting existing files.
10. **Operation Cancellation:** Stops processing at stage checkpoints, cleans up scratch directory, leaves source document intact.
