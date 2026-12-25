# Startup-PDF — Production Release Checklist

- [x] Canonical 33-tool catalog validated (`python contracts/validate_catalog.py`)
- [x] Backend Ruff (`ruff check .`), Mypy (`mypy app`), and Pytest (`141 passed`) green
- [x] Website TypeScript (`tsc --noEmit`), ESLint (`next lint`), Vitest (`106 passed`), and `next build` (44/44 routes) green
- [x] HTTP security headers enabled on backend and website
- [x] Output artifact download endpoints (`/files/{id}/download` & `/jobs/{id}/download`) verified E2E
- [x] Liveness & readiness probes (`/health/live`, `/health/ready`) implemented and tested
- [x] CycloneDX 1.5 SBOM files generated in `docs/release/sbom/`
- [x] Production `Dockerfile`, `.env.example`, `docker-compose.prod.yml`, and `CHANGELOG.md` created
- [ ] Resolve GitHub Actions billing/spending limit and verify green remote CI on PR #3
- [ ] Merge PR #3 (and Phase 14 branch) into `main` with user authorization
- [ ] Generate `mobile/android` & `mobile/ios` shells (`flutter create`), configure release signing keys, and run `flutter test` / `flutter build appbundle` on a Flutter SDK host
