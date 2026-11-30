# Startup-PDF — Phase 14 Dependency, License & Supply-Chain Audit

**Document ID:** DEP-PHASE-14-001  
**Project:** Startup-PDF  
**Date:** 2026-11-30

---

## 1. SBOM Generation

CycloneDX 1.5 SBOM artifacts were generated directly from repository lockfiles and installed package metadata using `python scripts/generate_sbom.py`:

| Subsystem | SBOM Artifact | Components Count | Source |
|---|---|---|---|
| **Backend (Python)** | [`docs/release/sbom/backend-cyclonedx.json`](release/sbom/backend-cyclonedx.json) | 11 | `backend/pyproject.toml` + `importlib.metadata` |
| **Website (Node.js)** | [`docs/release/sbom/website-cyclonedx.json`](release/sbom/website-cyclonedx.json) | 478 | `website/package-lock.json` |
| **Mobile (Flutter/Dart)** | [`docs/release/sbom/mobile-cyclonedx.json`](release/sbom/mobile-cyclonedx.json) | 32 | `mobile/pubspec.lock` |

---

## 2. License Audit Findings

- **Backend (Python):** 100% permissive licenses across all runtime and dev dependencies (`MIT`, `BSD-3-Clause`, `Apache-2.0`, `MIT-CMU`). Zero GPL or AGPL PDF libraries (e.g., no PyMuPDF/AGPL).
- **Website (Node.js, 478 packages):** 418 `MIT`, 26 `ISC`, 13 `Apache-2.0`, 7 `BSD-2-Clause`, 3 `BSD-3-Clause`, 3 `BlueOak-1.0.0`, 1 `Python-2.0`, 1 `CC-BY-4.0`, 1 `CC0-1.0`, 1 `0BSD`, 1 `(MIT OR CC0-1.0)`, 1 `MPL-2.0` (weak file-level copyleft), and 2 `UNKNOWN` transitive metadata entries. Zero GPL/AGPL packages.
- **Mobile (Flutter/Dart):** Pure-Dart PDF parser/writer with zero third-party native PDF C/C++ bindings; dependencies limited to `flutter`, `flutter_riverpod`, `go_router`, and `flutter_lints` (BSD-3-Clause / MIT).

---

## 3. Supply-Chain Notes

- External native tools (`tesseract` for full OCR text recognition, LibreOffice for high-fidelity Office rendering) are intentionally decoupled as optional host binaries rather than bundled GPL/AGPL libraries.
- Vulnerability scanners (`pip-audit`, `npm audit`) were not run against external online vulnerability databases during this offline/local verification pass; running `npm audit` and `pip-audit` in CI prior to public launch is recommended.
