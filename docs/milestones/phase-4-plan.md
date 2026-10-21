# Startup-PDF — Phase 4 Master Implementation Plan
## Core Offline PDF Tools: Merge, Split, Remove, Extract, Reorder and Rotate

**Document ID:** MLS-PLN-004  
**Project:** Startup-PDF  
**Phase:** 4 of 14 — Core Offline PDF Organization Tools  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Engineering Team  
**Status:** APPROVED & ACTIVE  

---

## 1. Executive Summary & Goals

Phase 4 delivers six genuine, production-grade PDF organization and transformation tools directly in the Flutter mobile application (`mobile/`):
1. **Merge PDF (`merge-pdf`)**: Combine 2 or more PDF documents with custom ordering into a unified ISO 32000-1 document.
2. **Split PDF (`split-pdf`)**: Divide a PDF into single pages, page ranges ("1-3, 4-6"), or extracted subsets with structured multi-file generation.
3. **Remove Pages (`remove-pages`)**: Strip selected pages (via range or index list) while strictly enforcing non-empty remainder constraints.
4. **Extract Pages (`extract-pages`)**: Extract arbitrary pages into a single cohesive document or separate documents, supporting both natural and user-specified sequences.
5. **Organize/Reorder Pages (`organize-pages`)**: Permute and re-sequence all document pages visually or programmatically.
6. **Rotate PDF (`rotate-pdf`)**: Rotate all, odd, even, or specific pages by 90°, 180°, or 270°, accumulating existing/inherited rotation modulo 360°.

### Core Guarantees:
- **100% Offline Processing**: All operations execute locally in pure Dart (`DartPdfEngine`) with zero network dependencies or cloud fallbacks.
- **Strict Non-Destructive Invariance**: Original files are treated as read-only and never modified or deleted.
- **Deep Output Validation**: Every generated file is verified for ISO 32000-1 header (`%PDF-`), valid cross-reference table, `/Catalog` dictionary, and exact expected page count before declaring success.
- **Isolated Scratch Pipeline**: Temporary artifacts are segregated in `startup_pdf_scratch/${opId}/` and purged in `finally` blocks, while verified outputs are preserved in `LocalFilePipeline.defaultOutputDirectory`.
- **Cooperative Cancellation**: All long-running operations accept `CancellationToken` and report honest progress stages.

---

## 2. Gap Analysis & Existing Baseline (From Phase 3)

| Component / Tool | Current State in Phase 3 | Phase 4 Required Work |
| :--- | :--- | :--- |
| `PageRangeParser` | Embedded in `ValidatedPageRange` with sorting constraint | Create standalone `mobile/lib/core/utilities/page_range_parser.dart`, support multiple range splitting ("1-3, 4-6"), sequence preservation ("3, 1, 2"), and permutations |
| `merge-pdf` | Implemented in `PdfDocumentManipulator` | Build dedicated Flutter UI with file list reordering and delete actions; add integration tests |
| `split-pdf` | Single range extract only | Implement multi-file split (single-page burst, range groups), separate output naming (`doc_page_1.pdf`), and UI |
| `remove-pages` | Engine method exists | Build interactive UI with page chips/range inputs and remainder guard; test edge cases |
| `extract-pages` | Engine method exists (sorted only) | Add user sequence preservation, separate file vs single file options, and UI |
| `organize-pages` | Undeclared in `DartPdfEngine` and catalog marked `planned` | Implement `reorderPages` in `PdfDocumentManipulator`, declare in `EngineCapability`, build drag-and-drop / move up/down UI, update catalog |
| `rotate-pdf` | Direct `/Rotate` overwrite | Account for inherited page rotation from parent `/Pages` tree, support odd/even/all modes, and build rotation UI |
| Routing & UI | Only `/viewer` and `/tools` catalog | Add 6 dedicated tool routes in `app_router.dart`, connect `ToolCatalogScreen`, add Home screen shortcuts |
| Catalog Integrity | Tools marked `in_development` or `planned` | Update 6 tools to `available` in `tool-catalog.json`, `tool_catalog_data.dart`, `tool-inventory.md`, and update validator script |

---

## 3. Work Breakdown Structure (WBS)

### Step 1: Common Page Range Parser & Validator
- File: `mobile/lib/core/utilities/page_range_parser.dart`
- Capabilities:
  - Single pages, ranges ("1-3"), combinations ("1, 3, 5-8"), keywords ("all", "odd", "even").
  - Multi-range parsing for splitting: "1-3, 4-6" -> `List<ValidatedPageRange>`.
  - Permutation parsing for organize: "3, 1, 2" -> ordered indices validation.
  - Strict boundary checks against `totalPages` (1-based user input, 0-based internal).
  - Clear, actionable error messages with typed `InvalidInputError`.
- Update `ValidatedPageRange` to support `sequence(List<int> orderedIndices, int totalPages)` and order preservation.

### Step 2: Engine & Document Manipulator Enhancements
- File: `mobile/lib/domain/models/engine_capabilities.dart`:
  - Add `EngineCapability.organizePages`.
  - Include `'organize-pages'` in `DartPdfEngine.capabilities.supportedToolIds`.
- File: `mobile/lib/domain/models/pdf_operation.dart`:
  - Add `PdfOperationType.organizePages`.
  - Add `PdfOperationRequest.organizePages(...)`.
  - Add `List<String> outputFilePaths` in `PdfOperationResult` for multi-file operations.
- File: `mobile/lib/services/pdf/parser/pdf_document_manipulator.dart`:
  - Implement `reorderPages(ParsedPdfDocument doc, List<int> newZeroBasedOrder)`.
  - Enhance `rotatePages` to base rotation on effective/inherited geometry rotation.
- File: `mobile/lib/services/pdf/adapters/dart_pdf_engine.dart`:
  - Add execution handler for `organize-pages`.
  - Add multi-file validation support.

### Step 3: Processing Service Orchestration
- File: `mobile/lib/services/processing/pdf_processing_service.dart`:
  - Implement `organizePages({operationId, inputFilePath, pageOrder, ...})`.
  - Implement `splitDocument({operationId, inputFilePath, strategy, ...})` with `SplitStrategy.singlePages`, `SplitStrategy.byRanges`, and `SplitStrategy.extractRange`.
  - Multi-output validation and staging.

### Step 4: UI Architecture & Screens
- Directory: `mobile/lib/features/tools/screens/`:
  - `merge_pdf_screen.dart`: Multi-document picker, drag/reorder list, remove item, merge button.
  - `split_pdf_screen.dart`: Mode selector (Single pages vs Page ranges), range inputs, split execution.
  - `remove_pages_screen.dart`: Document preview, page selector chips/text range, remainder validator.
  - `extract_pages_screen.dart`: Mode selector (Combined document vs Separate files), range input, sequence preservation toggle.
  - `organize_pages_screen.dart`: Page cards grid with Move Left / Move Right / Reorder controls, reset order.
  - `rotate_pdf_screen.dart`: Angle selector (90°, 180°, 270°), target selector (All, Odd, Even, Custom Range), visual rotation preview.
- Directory: `mobile/lib/features/tools/widgets/`:
  - `tool_workflow_scaffold.dart`: Common header, file selector, processing progress banner, cancellation button, result card with open/share/done.
  - `page_thumbnail_card.dart`: Clean, accessible representation of a page with geometry and rotation indicators.
- Router & Catalog:
  - Register all 6 routes in `mobile/lib/app/router/app_router.dart`.
  - Wire tapping cards in `ToolCatalogScreen` to navigate directly to tool routes.
  - Add quick action cards on `HomeScreen`.

### Step 5: Test Suite Expansion
- `mobile/test/core/page_range_parser_test.dart`: Exhaustive test of parsing, edge cases, negative numbers, out of bounds, syntax errors.
- `mobile/test/services/dart_pdf_engine_test.dart`: Tests for `organize-pages`, inherited rotation in `rotate-pdf`.
- `mobile/test/services/pdf_processing_service_test.dart`: Complete tests for all 6 operations, including multi-file split, cancellation, and validation errors.
- `mobile/test/features/tools_screens_test.dart`: Widget tests verifying form inputs, validation errors, processing states, and success navigation.

### Step 6: Contracts, Catalog & Documentation
- Update `contracts/tool-catalog.json`:
  - `status: "available"`
  - `availability: "available"`
  - For `merge-pdf`, `split-pdf`, `remove-pages`, `extract-pages`, `organize-pages`, `rotate-pdf`.
- Update `scripts/validate_catalog.py` to recognize the 6 verified offline tools as legitimately available.
- Sync `mobile/lib/data/local/tool_catalog_data.dart` and `docs/product/tool-inventory.md`.
- Create `docs/engineering/core-pdf-tools.md`.
- Create `docs/milestones/phase-4-report.md`.
- Run catalog validation and tests.
- Git commit and push to `origin/main`.

---

## 4. Acceptance Criteria Checklist

- [ ] All 6 tools execute 100% offline with `DartPdfEngine`.
- [ ] Source documents remain completely untouched (verified non-destructive).
- [ ] Output documents pass ISO 32000-1 validation (header, xref, catalog, page count).
- [ ] `PageRangeParser` handles all expression formats and edge cases cleanly.
- [ ] UI for all 6 tools conforms to Phase 2 tokens and provides progress, cancellation, error recovery, and result views.
- [ ] Unit, service, and widget test coverage verifies all tools and edge cases.
- [ ] `contracts/tool-catalog.json` and documentation are synchronized and verified.
