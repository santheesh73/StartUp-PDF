# Startup-PDF — Cross-Platform Testing Strategy & Regression Specification
## Phase 8 Cross-Engine Verification Suite

**Document ID:** DOC-TEST-008  
**Project:** Startup-PDF  
**Subsystems:** Website (`website/`), Backend (`backend/`), Mobile (`mobile/`), Contracts (`contracts/`)  
**Date:** 2026-10-22  

---

## 1. Overview & Testing Philosophy

Cross-platform PDF tooling presents a fundamental verification challenge: **different PDF processing engines legitimately produce different binary outputs**. Compression dictionaries, indirect object ordering, cross-reference table formatting, and font subset identifiers naturally vary between Flutter's Dart engine and the Python backend engine.

Startup-PDF enforces an **observable structural invariant testing strategy**:
1. We do **not** require byte-for-byte binary equality across engines.
2. We strictly verify **observable semantic invariants**:
   - Exact page counts.
   - Exact page ordering (permutations).
   - Exact rotation angles (modulo 360 clockwise).
   - ISO 32000-1 magic byte headers (`%PDF-`) and end-of-file markers (`%%EOF`).
   - Non-destructive source preservation.
   - Clean failure on out-of-bounds or invalid inputs.

---

## 2. Shared Test Fixture Corpus

All platforms utilize non-sensitive, legally unencumbered ISO 32000-1 fixtures generated purely from code or committed in tests:

| Fixture | Characteristics | Primary Use Cases |
|---|---|---|
| **Single-Page PDF** | 1 page, 612x792 pt, default 0° rotation | Baseline inspection, empty-removal checks, error boundaries |
| **Two-Page PDF** | 2 pages, contiguous | `remove-pages` (verify at least 1 page remains), `split-pdf` |
| **Three-Page PDF** | 3 pages, distinct object IDs `[3, 4, 5]` | `organize-pages` (order `[3, 1, 2]`), `extract-pages`, `remove-pages` |
| **Multi-Page Rotated** | Mixed 0°, 90°, 180°, 270° rotations | `rotate-pdf` (cumulative angle verification modulo 360) |

---

## 3. Dedicated Cross-Platform Test Suites

### 3.1 Website Test Suite (`website/tests/cross-platform-parity.test.ts`)
- **Canonical ID Match:** Asserts all 33 canonical tool IDs match `contracts/tool-catalog.json`.
- **Dual-Platform Set:** Asserts `rotate-pdf`, `organize-pages`, `remove-pages`, `extract-pages` are verified online.
- **Range Parser Parity:** Tests `"all"`, `"odd"`, `"even"`, `"1, 3-4; 5"`.
- **Permutation Invariant:** Tests duplicate rejection and length validation.
- **Angle Normalization:** Tests 90, 180, 270, 360 &rarr; 0, -90 &rarr; 270.
- **Filename Safety:** Tests path traversal neutralization (`../../../etc/passwd.pdf`).

### 3.2 Backend Test Suite (`backend/tests/test_cross_platform_parity.py` & `test_parity_operations.py`)
- **Catalog Route Integrity:** Verifies `/api/v1/tools` serves all 33 canonical tools.
- **Engine Capability Declaration:** Verifies `StandardPdfEngine.SUPPORTED_TOOLS` matches the 4 dual-platform tools.
- **Index Translation:** Proves `_parse_page_selection` produces exact 0-based indices matching mobile.
- **End-to-End Processing:** Tests `rotate-pdf`, `organize-pages`, `remove-pages`, and `extract-pages` against real PDF fixtures.
- **Post-Transformation Verification:** Ensures output re-parsing verifies expected page count and structure.

### 3.3 Mobile Test Suite (`mobile/test/domain/cross_platform_parity_test.dart`)
- **Canonical 33 Match:** Asserts `ToolCatalogData.allTools` contains all 33 canonical tools with unique routes.
- **Range Parser Keywords:** Verifies `PageRangeParser.parseToIndices` handles `"odd"`, `"even"`, `"all"`.
- **Delimiters:** Verifies comma and semicolon handling.
- **Permutation Rules:** Verifies duplicate and incomplete permutation rejection.

---

## 4. Automated Execution Commands

```bash
# 1. Contracts & Catalog Validation
python contracts/validate_catalog.py

# 2. Website Suite
cd website
npm test
npm run typecheck
npm run lint
npm run build

# 3. Backend Suite
cd ../backend
python -m pytest
python -m ruff check .
python -m mypy app

# 4. Mobile Suite
cd ../mobile
flutter test
```
