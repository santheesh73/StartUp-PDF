# Release Verification Checklist

**Document ID:** REL-CHK-001  
**Project:** Startup-PDF  
**Scope:** Pre-Release Validation for All Phases

---

## 1. Static Analysis & Hygiene

- [ ] Repository working tree is clean; no untracked or scratch files.
- [ ] No hardcoded passwords, tokens, API keys, or private keys exist in any file.
- [ ] `.gitignore` covers all platform build artifacts (`build/`, `.next/`, `__pycache__/`, `venv/`).
- [ ] `.env.example` contains only placeholder non-sensitive keys.
- [ ] `LICENSE` is present and third-party dependencies comply with permissive license rules (No AGPL).

---

## 2. Contracts & Specifications

- [ ] `contracts/tool-catalog.json` contains exactly 33 unique tool IDs.
- [ ] JSON syntax in all contract files is valid.
- [ ] `contracts/openapi.yaml` validates against OpenAPI 3.1 schema.
- [ ] Next.js Zod schemas and FastAPI Pydantic models align with contract definitions.

---

## 3. Mobile Application (Flutter)

- [ ] `flutter pub get` resolves all dependencies without version conflicts.
- [ ] `flutter analyze --no-fatal-infos` completes with 0 errors and 0 warnings.
- [ ] `flutter test` passes 100% of unit and widget tests.
- [ ] App launches and renders `HomeScreen` without crashes or rendering overflows.
- [ ] Offline verification: App functions without network connectivity.

---

## 4. Website & Online Workspace (Next.js)

- [ ] `npm run typecheck` passes with strict TypeScript checks enabled.
- [ ] `npm run lint` passes without ESLint errors.
- [ ] `npm test` passes all Vitest unit and schema test suites.
- [ ] `npm run build` succeeds and produces optimized production bundles.
- [ ] Public routes (`/`, `/features`, `/privacy`, `/faq`, `/download`, `/contact`, `/workspace`) render properly.

---

## 5. Backend Processing Service (FastAPI)

- [ ] `ruff check .` passes with 0 linting errors.
- [ ] `mypy app` passes with strict type checking.
- [ ] `pytest` passes all test suites (`test_health.py`, `test_jobs.py`).
- [ ] `/api/v1/health` reports true, honest operational status of configured engines.
- [ ] Request validation correctly rejects invalid inputs with HTTP 422.
