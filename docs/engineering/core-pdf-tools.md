# Core Offline PDF Organization Tools Architecture & Implementation
## Deep Technical Specification for Merge, Split, Remove, Extract, Organize, and Rotate

**Document ID:** ENG-CORE-004  
**Project:** Startup-PDF  
**Phase:** 4 of 14 — Core Offline PDF Organization Tools  
**Date:** 2026-10-21  
**Author:** Antigravity Principal Architecture & Engineering Team  
**Status:** APPROVED & VERIFIED  

---

## 1. Architectural Overview & Design Philosophy

Phase 4 establishes six production-grade local PDF organization tools in Startup-PDF:
1. **Merge PDF (`merge-pdf`)**
2. **Split PDF (`split-pdf`)**
3. **Remove Pages (`remove-pages`)**
4. **Extract Pages (`extract-pages`)**
5. **Organize/Reorder Pages (`organize-pages`)**
6. **Rotate PDF (`rotate-pdf`)**

All operations adhere to six foundational principles:
- **100% Offline Local Processing**: Pure Dart implementation (`DartPdfEngine`) with zero network dependencies, external HTTP calls, or cloud backends.
- **Strict Non-Destructive Invariance**: Original source documents are opened strictly in read-only mode and are never modified, renamed, or unlinked.
- **Deep Structural ISO 32000-1 Validation**: Every generated output document is independently reopened, parsed, and checked for valid `%PDF-` header, cross-reference table, `/Catalog` root, and exact expected page counts prior to declaring success.
- **Cooperative Cancellation**: Every long-running operation checks `CancellationToken.isCancelled` between processing stages and cleans up temporary working copies immediately upon cancellation.
- **Staged Working Pipeline**: Operations create temporary working copies in `${tempDir}/startup_pdf_scratch/${opId}/`, execute transformations, write output to `LocalFilePipeline.defaultOutputDirectory`, and unconditionally purge scratch workspaces in `finally` blocks.
- **Typed Error Hierarchy**: Operations return typed `Result<T, AppError>` models, distinguishing `InvalidInputError`, `PdfCorruptedError`, `PdfPasswordRequiredError`, `OperationCancelledError`, and `OutputValidationError`.

---

## 2. Shared Processing Pipeline

The six tools follow a unified, deterministic pipeline orchestrated by `PdfProcessingService`:

```
[User Request / UI]
       │
       ▼
1. Validate Inputs (file existence, magic bytes %PDF-)
       │
       ▼
2. Validate Options & Page Range (PageRangeParser / ValidatedPageRange)
       │
       ▼
3. Stage Working Copies in Scratch Directory (startup_pdf_scratch/{opId}/)
       │
       ▼
4. Dispatch to DartPdfEngine with CancellationToken
       │
       ▼
5. Perform ISO 32000-1 Transformation (PdfDocumentManipulator)
       │
       ▼
6. Stream Serialization via PdfWriter (Standard xref & trailer)
       │
       ▼
7. Deliver Output to Persistent Destination (startup_pdf_outputs/)
       │
       ▼
8. Deep Output Validation (reopen, parse, assert header, xref, Catalog, page count)
       │
       ▼
9. Clean Up Scratch Workspace in finally block (guaranteed deletion)
       │
       ▼
10. Return Typed PdfOperationResult
```

---

## 3. Tool Specifications & Algorithms

### 3.1 Merge PDF (`merge-pdf`)
- **Objective**: Concatenate two or more independent PDF documents into a unified, valid document preserving custom document order and internal page sequences.
- **Algorithm**:
  1. Parse all source documents into `ParsedPdfDocument` representations.
  2. Enforce minimum document constraint ($N \ge 2$).
  3. Pre-allocate unified `/Pages` (ID 1), `/Catalog` (ID 2), and `/Info` (ID 3) indirect object numbers.
  4. Build a continuous, collision-free object ID space: assign each source document's indirect objects new IDs mapped through `idMap[oldId] = currentObjId++`.
  5. Remap all internal indirect references (`PdfIndirectRef`) within objects, arrays, and dictionaries.
  6. Re-parent every page dictionary to the unified `/Pages` root, preserving or injecting explicit `MediaBox` geometry if inherited from the source document's parent node.
  7. Assemble a unified `/Pages` dictionary with `Kids` array containing all remapped page references in requested order, with `Count` set to the total page sum.
  8. Serialize via `PdfWriter` and validate that total output pages equal $\sum \text{input pages}$.

### 3.2 Split PDF (`split-pdf`)
- **Objective**: Divide a document into multiple output files using either:
  a) Single-page burst (each page becomes a distinct 1-page PDF).
  b) Page ranges (e.g. `"1-3, 4-6"` yielding `doc_part_1.pdf` and `doc_part_2.pdf`).
- **Algorithm**:
  1. Validate source document and determine splitting strategy.
  2. Parse range expression using `PageRangeParser.parseMultipleRanges(expression, totalPages)`.
  3. For each sub-range, generate an isolated extraction task targeting `part_N.pdf`.
  4. Perform transitive dependency object tracing from each sub-range's page nodes to collect reachable fonts, resources, and content streams.
  5. Remap references, synthesize isolated `/Catalog` and `/Pages` objects for each part, and serialize.
  6. Validate each generated part document independently (header, xref, catalog, page count).
  7. Return `PdfOperationResult` containing all generated output paths in `outputFilePaths`.

### 3.3 Remove Pages (`remove-pages`)
- **Objective**: Strip selected pages while guaranteeing document integrity and non-empty output.
- **Constraints**:
  - Selected pages must be within bounds $1 \le p \le N$.
  - At least one page must remain: $\text{count}(\text{selected}) < N$. If $\text{count}(\text{selected}) \ge N$, return `InvalidInputError`.
- **Algorithm**:
  1. Deduplicate selected page indices.
  2. Compute complementary remaining indices: $\text{remaining} = \{ i \in [0, N-1] \mid i \notin \text{removed} \}$.
  3. Construct a `ValidatedPageRange` from remaining indices.
  4. Extract remaining pages into a new document using the standard transitive object isolation algorithm.
  5. Validate that the output page count exactly equals $N - \text{count}(\text{removed})$.

### 3.4 Extract Pages (`extract-pages`)
- **Objective**: Extract an arbitrary subset of pages into a new combined PDF or separate PDF files.
- **Features**:
  - Arbitrary range expressions (`"1-3, 5, 7-10"`, `"odd"`, `"even"`, `"all"`).
  - User-specified sequence preservation (`"3, 1, 2"` exports pages in that exact sequence).
  - Optional multi-file export: each extracted page becomes an independent file.
- **Algorithm**:
  1. Parse expression with `PageRangeParser.parse(expression, totalPages, preserveOrder: preserveUserOrder)`.
  2. If single-file mode: extract target page nodes in the specified order, copy reachable objects, construct `/Pages` with `Kids` matching the requested sequence.
  3. If multi-file mode: iterate through indices, generating individual 1-page validated output documents.
  4. Validate all output documents.

### 3.5 Organize/Reorder Pages (`organize-pages`)
- **Objective**: Rearrange and permute page sequences within a document.
- **Constraints**:
  - Target order must be a valid permutation of $0..N-1$.
  - Must contain exactly $N$ elements without duplicates or out-of-bounds indices.
- **Algorithm**:
  1. Validate permutation sequence via `PageRangeParser.parsePermutation(sequenceText, totalPages)`.
  2. Construct `ValidatedPageRange.sequence(orderedIndices, totalPages)`.
  3. Extract document pages in the new permutation order, creating remapped page references with updated `/Pages` `Kids` order and re-parenting.
  4. Validate output document: confirm ISO 32000 structure and verify that output page count equals source page count.

### 3.6 Rotate PDF (`rotate-pdf`)
- **Objective**: Apply orthogonal rotations (90°, 180°, 270° clockwise) to all pages, odd pages, even pages, or custom page ranges.
- **Inheritance Handling**:
  - In ISO 32000-1, `/Rotate` can be inherited from parent `/Pages` tree nodes.
  - The engine resolves effective base rotation from `doc.pages[i].geometry.rotation` rather than assuming 0 when the `/Page` dictionary lacks a direct `/Rotate` key.
  - New rotation is computed as: $\text{effectiveRotation} = (\text{baseRotation} + \text{requestedDegrees}) \pmod{360}$.
- **Algorithm**:
  1. Normalize rotation degrees: $\Delta\theta \in \{90, 180, 270\}$.
  2. Identify target page object IDs from the validated page range.
  3. Clone document objects, updating `/Rotate` in target page dictionaries to the accumulated angle.
  4. Serialize document with updated cross-reference table.
  5. Reopen output document and verify that total page count is preserved and rotation attributes are correctly updated.

---

## 4. Common Page Range Parser (`PageRangeParser`)

Located at `mobile/lib/core/utilities/page_range_parser.dart`, this utility provides standardized parsing and boundary validation across the mobile application:

| Expression Format | Example | Parsed 0-Based Indices | Description |
| :--- | :--- | :--- | :--- |
| Single Page | `"3"` | `[2]` | Single page selection |
| Contiguous Range | `"2-5"` | `[1, 2, 3, 4]` | Inclusive contiguous range |
| Reversed Bounds | `"5-2"` | `[1, 2, 3, 4]` (or `[4, 3, 2, 1]` if order preserved) | Automatically handled |
| Combinations | `"1-2, 5; 7-9"` | `[0, 1, 4, 6, 7, 8]` | Supports comma and semicolon delimiters |
| Keyword "all" | `"all"` | `[0, 1, ..., N-1]` | All document pages |
| Keyword "odd" | `"odd"` | `[0, 2, 4, ...]` | 1-based odd pages (1, 3, 5...) |
| Keyword "even" | `"even"` | `[1, 3, 5, ...]` | 1-based even pages (2, 4, 6...) |
| Multi-Ranges | `"1-2, 3-4"` | `[[0, 1], [2, 3]]` | Used for `split-pdf` sub-parts |
| Permutations | `"3, 1, 2"` | `[2, 0, 1]` | Strict permutation validation for `organize-pages` |

---

## 5. Mobile User Experience & Design Tokens

Each tool screen conforms to the Phase 2 design system (`AppTheme`, `AppColors`, `AppSpacing`, `AppRadius`):
- **Tool Header**: Standard title, description, and "100% Offline" status badge.
- **Document Selection**: Document card with filename, page count, and file size. Includes "Load Sample Document" capability for instant verification on any physical device or emulator without external file picker dependencies.
- **Tool Controls**: Clean controls tailored to each operation (split mode radios, rotation chips, interactive page thumbnail cards with move left/right controls).
- **Processing State**: Honest progress indicator with indeterminate spinner or staged percentage, stage description, and cancellation button.
- **Success View**: Verified output card showing generated file paths, total page count, size, duration, "Open in Viewer", and "Process Another".
- **Error View**: `ErrorView` component with actionable error message and "Retry" action.
- **Navigation**: All 6 tools are registered in `appRouter` and accessible via direct routes (`/tools/{toolId}`), the Tool Catalog, and Home screen quick-action cards.
