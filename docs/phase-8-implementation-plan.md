# Startup-PDF — Phase 8 Implementation Plan
## Cross-Platform Tool Parity, Capability Reconciliation & Integration

**Plan ID:** PLN-PHASE-8-001  
**Project:** Startup-PDF  
**Target Phase:** Phase 8 of 14 — Mobile-Web Parity & Capability Reconciliation  
**Date:** 2026-10-22  
**Status:** APPROVED & EXECUTED  

---

## 1. Objectives

1. Reconcile tool availability and behavioral semantics across Flutter Mobile, Next.js Website, and FastAPI Backend.
2. Formulate the canonical Cross-Platform Capability Matrix (`docs/cross-platform-capability-matrix.md`) for all 33 canonical tools.
3. Standardize 1-based user-facing page numbering, keyword syntax (`all`, `odd`, `even`), and range parsing across all clients and the backend.
4. Expand backend `StandardPdfEngine` to achieve verified online processing for core organization tools: `rotate-pdf`, `organize-pages`, `remove-pages`, `extract-pages`.
5. Upgrade the website workspace to provide interactive online processing for all 4 verified tools.
6. Build and execute a cross-platform regression test suite verifying invariant observable behaviors (page count, ordering, rotation, non-destructive source preservation).
7. Ensure zero CI regressions across Contracts, Website, Backend, and Mobile test suites.
8. Synchronize all verified changes to the new branch `feat/phase-8-tool-parity` on GitHub.

---

## 2. Workstreams & Planned Changes

### Workstream 1: Audits & Capability Specification
- **Deliverables:** `docs/phase-8-audit.md`, `docs/cross-platform-capability-matrix.md`, `docs/tool-behavior-contracts.md`.
- **Scope:** Document exact statuses across 33 tools, distinguish maturity levels (`verified`, `planned`, `unavailable`), and formalize behavioral contracts.

### Workstream 2: Contract Reconciliation & Parser Parity
- **Website:** Extend `website/lib/validation.ts` with `parsePageRanges` supporting `odd`, `even`, semicolons, and add `parsePermutation` and `validatePageSelectionParameters`.
- **Backend:** Implement `_parse_page_selection` in `backend/app/engines/adapters/standard_engine.py` to accept identical range syntax.
- **Mobile:** Confirm `PageRangeParser` syntax consistency.

### Workstream 3: Backend Core Engine Expansion
- **File:** `backend/app/engines/adapters/standard_engine.py`
- **Enhancements:**
  - Update `SUPPORTED_TOOLS = {"rotate-pdf", "organize-pages", "remove-pages", "extract-pages"}`.
  - Implement ISO 32000-1 `/Pages` object tree manipulation (`_update_pages_root`, `_ensure_parent_ref`).
  - Implement `organize-pages` permutation ordering.
  - Implement `remove-pages` with total-removal safeguard.
  - Implement `extract-pages` with target page re-indexing.
  - Update `_verify_output_invariants` to validate page counts and structures.

### Workstream 4: Website Workspace Integration
- **Files:** `website/lib/catalog.ts`, `website/components/workspace/workspace-view.tsx`, `website/components/workspace/page-selection-settings.tsx`.
- **Enhancements:**
  - Update `ONLINE_VERIFIED_TOOLS` to include all 4 verified tools.
  - Add `PageSelectionSettings` component for page inputs and permutations.
  - Support job parameter formulation for `remove-pages`, `extract-pages`, and `organize-pages`.

### Workstream 5: Cross-Platform Regression Test Suite
- **Files:**
  - `website/tests/cross-platform-parity.test.ts`
  - `backend/tests/test_parity_operations.py`
  - `backend/tests/test_cross_platform_parity.py`
  - `mobile/test/domain/cross_platform_parity_test.dart`
- **Deliverables:** `docs/cross-platform-testing.md`.

### Workstream 6: Verification, Reporting & Git Synchronization
- Run all 4 test suites.
- Write `docs/phase-8-implementation-report.md`.
- Commit and push to branch `feat/phase-8-tool-parity`.
