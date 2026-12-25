# Startup-PDF — CI/CD Remediation Report

**Date:** 2026-11-30

## 1. Remote GitHub Actions Status
- GitHub Actions workflow `.github/workflows/ci.yml` defines 4 jobs (`contracts`, `mobile`, `website`, `backend`).
- Remote runner execution on PR #3 remains blocked by GitHub account billing/spending limits on private repository runner minutes (`"The job was not started because recent account payments have failed or your spending limit needs to be increased."`). Remote CI cannot be claimed as passed until billing is resolved.

## 2. Reproducible Local Quality Gates (Verified)
- Contracts: `python contracts/validate_catalog.py` & `python scripts/validate_catalog.py` -> **PASSED (33/33)**
- Backend Ruff: `cd backend && python -m ruff check .` -> **PASSED (0 errors)**
- Backend Mypy: `cd backend && python -m mypy --config-file pyproject.toml app` -> **PASSED (84 files, 0 issues)**
- Backend Pytest: `cd backend && python -m pytest -p no:schemathesis tests` -> **146 passed, 0 failed**
- Website Typecheck / ESLint / Vitest / Build: **PASSED** (0 TS errors, 0 ESLint warnings, 106/106 tests, 44/44 static pages)
- Mobile SDK checks: **Not run on host** (Flutter/Dart SDK not installed).
