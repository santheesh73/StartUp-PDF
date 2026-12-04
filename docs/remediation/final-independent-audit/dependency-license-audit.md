# Independent Audit 9 — Dependency, License & SBOM Verification

**Audit Date:** 2026-12-01

## 1. Manifests & SBOM Consistency
- `docs/release/sbom/backend-cyclonedx.json` (11 Python packages from `backend/pyproject.toml` + `importlib.metadata`)
- `docs/release/sbom/website-cyclonedx.json` (478 Node.js packages from `website/package-lock.json`)
- `docs/release/sbom/mobile-cyclonedx.json` (32 Dart/Flutter packages from `mobile/pubspec.lock`)
- **Remediation Dependencies:** Zero third-party packages were added during Pre-Phase 15 remediation (SQLite `sqlite3`, `hashlib.scrypt`, `hmac` are Python stdlib).

## 2. License Findings
- **Backend:** 100% permissive (`MIT`, `BSD-3-Clause`, `Apache-2.0`, `MIT-CMU`). Zero GPL/AGPL.
- **Website:** 0 GPL/AGPL packages (`418 MIT`, `26 ISC`, `13 Apache-2.0`, `7 BSD-2-Clause`, `3 BSD-3-Clause`, `1 MPL-2.0`, `2 UNKNOWN` transitive metadata).
- **Mobile:** Permissive BSD/MIT (`flutter`, `flutter_riverpod`, `go_router`, `flutter_lints`).
- **Limitation:** Online vulnerability scanning (`pip-audit`, `npm audit`) was not executed.
