# Startup-PDF — Dependency, License & SBOM Validation Report

**Date:** 2026-11-30

## 1. Regenerated CycloneDX 1.5 SBOMs
Generated via `python scripts/generate_sbom.py`:
- `docs/release/sbom/backend-cyclonedx.json` — **11** Python packages (`FastAPI`, `Uvicorn`, `Pydantic`, `pydantic-settings`, `python-multipart`, `cryptography`, `Pillow`, `httpx`, `pytest`, `ruff`, `mypy`).
- `docs/release/sbom/website-cyclonedx.json` — **478** Node.js packages.
- `docs/release/sbom/mobile-cyclonedx.json` — **32** Dart/Flutter packages.

## 2. License Findings
- Zero new third-party dependencies were added during Pre-Phase 15 remediation (SQLite persistence, `scrypt` password hashing, and HMAC tokens use Python standard library!).
- **GPL / AGPL Exposure:** Zero GPL or AGPL packages in backend, website, or mobile.
- External binaries (`tesseract`, `libreoffice`, `verapdf`) remain decoupled optional host dependencies.
