# Phase 10 Implementation Plan

## Overview
Phase 10 delivers deep engineering for:
1. `repair-pdf` — Controlled structural recovery, XRef rebuild, corrupted stream salvage.
2. `protect-pdf` — ISO 32000-1 Standard Security Handler, AES/RC4 stream encryption, User/Owner passwords.
3. `unlock-pdf` — Authorized password-based decryption, `/Encrypt` removal, verified output.
4. `redact-pdf` — Permanent underlying content and glyph purge, metadata sanitization, rotation-aware.
5. `ocr-pdf` — Document input inspection (extractable text vs image), searchable PDF text layer embedding, transparent missing-engine diagnostics.
6. `scan-to-pdf` — Multi-image compilation and OCR integration.

## Architectural Layers
```
┌─────────────────────────────────────────────────────────────┐
│                      Contracts Layer                        │
│   tool-catalog.json, openapi.yaml, schemas/job.json         │
└──────────────────────────────┬──────────────────────────────┘
                               │
       ┌───────────────────────┴───────────────────────┐
       ▼                                               ▼
┌──────────────────────────────┐        ┌──────────────────────────────┐
│        Website Layer         │        │        Backend Layer         │
│  - Tool Cards & Routes       │        │  - StandardPdfEngine         │
│  - Password & Redact Forms   │        │  - PdfRepairAdapter          │
│  - Verified Download Flow    │        │  - PdfSecurityAdapter        │
│  - Error & Warning Badges    │        │  - PdfRedactionAdapter       │
└──────────────────────────────┘        │  - OcrProcessingAdapter      │
                                        │  - Storage & Job Lifecycle   │
                                        └──────────────────────────────┘
```

## Step-by-Step Execution Sequence

1. **Backend Security Engine Module** (`app/engines/security/`):
   - `repair.py`: Raw PDF object parser, XRef reconstructor, trailer builder, structural validator.
   - `crypto.py`: ISO 32000-1 §7.6 key derivation, User/Owner verification, stream encryption/decryption.
   - `redaction.py`: Content stream tokenizer, text coordinate filter, string purge, blackout marker, metadata scrubber.
   - `ocr.py`: Document text layer inspector, invisible font/text layer overlay builder, OCR engine interface.
2. **Standard Engine Integration** (`app/engines/adapters/standard_engine.py`):
   - Add `"repair-pdf"`, `"unlock-pdf"`, `"protect-pdf"`, `"redact-pdf"`, `"ocr-pdf"`, `"scan-to-pdf"` to `SUPPORTED_TOOLS`.
   - Implement `process_job` branches calling dedicated adapters with deep invariant verification.
3. **Contracts & OpenAPI Update**:
   - Update `contracts/tool-catalog.json` tools: `repair-pdf`, `unlock-pdf`, `protect-pdf`, `redact-pdf`, `ocr-pdf` to status `available`.
   - Update `contracts/openapi.yaml` with parameter definitions for password, permissions, redactions, and recovery metadata.
4. **Website Integration**:
   - Add tool-specific parameter components for `protect-pdf` (passwords & permissions), `unlock-pdf` (password), `redact-pdf` (target text & regions), `repair-pdf`, and `ocr-pdf`.
   - Update `website/lib/api/types.ts` and `website/lib/schemas/job.ts`.
5. **Comprehensive Testing**:
   - Backend unit and security tests in `backend/tests/test_phase10_security.py`.
   - Invariant verification tests for repair, encryption, decryption, redaction, and OCR.
   - Website test execution via Vitest.
   - Contract validation via `python contracts/validate_catalog.py`.
6. **Documentation**:
   - `docs/pdf-repair-behavior.md`
   - `docs/pdf-encryption-and-password-handling.md`
   - `docs/redaction-security-model.md`
   - `docs/ocr-capability-and-limitations.md`
   - `docs/phase-10-security-testing.md`
   - `docs/known-limitations.md`
   - `docs/phase-10-implementation-report.md`
