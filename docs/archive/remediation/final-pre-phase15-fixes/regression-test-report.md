# Pre-Phase 15 Final Remediation — Regression Test Report

**Date:** 2026-12-04

## Executed Verification Commands & Results

| Suite | Command | Total | Passed | Failed | Skipped / Notes |
|---|---|---|---|---|---|
| **Contracts** | `python contracts/validate_catalog.py` | 33 tools | 33 | 0 | 8/8 categories verified |
| **Catalog Script** | `python scripts/validate_catalog.py` | 33 tools | 33 | 0 | OpenAPI + Mobile + Docs synced |
| **Backend Ruff** | `cd backend && python -m ruff check .` | 84+ files | All | 0 | 0 lint errors |
| **Backend Mypy** | `cd backend && python -m mypy --config-file pyproject.toml app` | 84 files | 84 | 0 | Strict typing clean |
| **Backend Pytest** | `cd backend && python -m pytest -p no:schemathesis tests` | 150 | **150** | **0** | `-p no:schemathesis` used locally due to Windows App Control blocking global `hypothesis` `_native` DLL |
| **Website Typecheck** | `cd website && npm run typecheck` | All | All | 0 | `tsc --noEmit` clean |
| **Website Lint** | `cd website && npm run lint` | All | All | 0 | 0 ESLint warnings/errors |
| **Website Vitest** | `cd website && npm test` | 109 | **109** | **0** | 12/12 test files passed |
| **Website Build** | `cd website && npm run build` | 44 routes | **44** | 0 | Production SSG build clean |
| **Mobile SDK** | `flutter format/analyze/test/build` | — | — | — | Not run (Flutter/Dart SDK absent on host) |
