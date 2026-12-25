# Independent Audit 10 — Independent Test & Static Analysis Evidence

**Audit Date:** 2026-12-01  
**Executed Directly Without Modifying Code**

## 1. Backend (`backend/`)
- **Ruff (`python -m ruff check .`):** **PASSED** (0 errors)
- **Mypy (`python -m mypy --config-file pyproject.toml app`):** **PASSED** (0 issues across 84 source files)
- **Pytest (`python -m pytest -p no:schemathesis tests`):**
  - **Total:** 146 tests
  - **Passed:** 145
  - **Failed:** 1 (`tests/test_end_to_end_rotation.py::test_end_to_end_pdf_upload_rotate_and_download` — failed with `assert 'expired' == 'succeeded'` due to persistent `./storage/startup_pdf.db` reusing yesterday's `"e2e-idem-rotation-001"` key across test runs)
  - **Skipped / Disabled:** `schemathesis` plugin disabled via `-p no:schemathesis` because global Python 3.14 `hypothesis` native DLL (`_native`) is blocked by Windows Application Control policy on this host.

## 2. Website (`website/`)
- **TypeScript (`npm run typecheck`):** **PASSED** (0 errors)
- **ESLint (`npm run lint`):** **PASSED** (0 warnings/errors)
- **Vitest (`npm test`):** **PASSED** (11 files, 106/106 tests passed, 0 failed, 0 skipped)
- **Production Build (`npm run build`):** **PASSED** (44/44 static pages generated)

## 3. Contracts (`contracts/` & `scripts/`)
- `python contracts/validate_catalog.py`: **PASSED** (33/33 tools, 8/8 categories)
- `python scripts/validate_catalog.py`: **PASSED** (33/33 tools, 8/8 categories)

## 4. Missing External Verification
- Flutter `dart format`, `flutter analyze`, `flutter test`, Android/iOS builds (no Flutter/Dart SDK on host).
- Docker container builds & Compose runtime (Docker daemon stopped on host).
- Remote GitHub Actions CI (account billing hold).
