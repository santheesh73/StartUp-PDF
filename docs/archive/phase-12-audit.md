# Startup-PDF — Phase 12 Pre-Implementation Audit
## Digital Signatures, PDF Comparison & Advanced Document Security

**Document ID:** AUD-PHASE-12-001  
**Project:** Startup-PDF  
**Target Phase:** Phase 12 of 14 — Digital Signatures, PDF Comparison & Document Security  
**Date:** 2026-11-21  
**Branch:** `feat/phase-12-signatures-comparison-security`  
**License Compliance Target:** 100% Permissive (BSD-3-Clause, MIT, Apache-2.0). Zero AGPLv3/GPL copyleft exposure.

---

## 1. Existing Architecture Findings

Startup-PDF has completed Phases 1–11 with an established modular architecture across three target environments:
1. **Shared Product Contracts (`contracts/`):**
   - `contracts/tool-catalog.json`: Strictly governs 33 canonical tools across 8 categories.
   - `contracts/openapi.yaml`: Declares `/api/v1` REST endpoints for tool discovery, file upload, job lifecycle, and document intelligence.
   - `scripts/validate_catalog.py`: Automated contract validator asserting 33/33 canonical tools, routes, and execution modes.
2. **Backend Services (`backend/`):**
   - Built on FastAPI, Pydantic v2, Python standard libraries, and `cryptography` 47.0.0.
   - `StandardPdfEngine`: Pure-Python ISO 32000-1 engine implementing page organization, repair, encryption/decryption (RC4-128/AES-128), redaction, invisible OCR text layers (`3 Tr`), capability-aware content overlays, interactive AcroForm appearance generation, and explicit form flattening.
   - `app/engines/pdf_utils.py`: Low-level tokenizer, balanced dictionary/array parser, string encoder/decoder, rotation coordinate mapper, and serializer.
   - `app/engines/intelligence/`: Document inspector, structural conformance validator, and metadata updater.
3. **Mobile Application (`mobile/`):**
   - Built on Flutter (Dart 3.4+) with Riverpod state management.
   - Zero-external-PDF-package pure-Dart engine (`DartPdfEngine`, `PdfParser`, `PdfDocumentManipulator`, `PdfEditingService`, `PdfFormService`, `DocumentIntelligenceService`).
   - 15 tools verified for 100% offline mobile execution with zero cloud telemetry.
4. **Website Application (`website/`):**
   - Built on Next.js 14 (App Router), TypeScript, Tailwind CSS, Zod, and Vitest.
   - Strongly typed `StartupPdfApiClient` handling file uploads, asynchronous job polling, and direct document intelligence endpoints.
   - Dynamic workspace routing (`WorkspaceView`) supporting custom settings panels, preflight confirmation, and download handling.

---

## 2. Capability Audit: Gaps vs Reusable Infrastructure

### A. Sign PDF (`sign-pdf`)
- **Current Status:** `in_development` in `tool-catalog.json`.
- **Reusable Infrastructure:**
  - *Backend:* `PdfEditingEngine` (visual overlay placement, PNG/JPEG image embedding, rotation coordinate mapping), `PdfFormEngine` (AcroForm field discovery, `/FT /Sig` widget detection), and `pdf_utils.py` (object serialization, xref tables).
  - *Mobile:* `PdfEditingService` (visual placement, image embedding), `PdfFormService` (signature widget detection).
  - *Cryptographic Primitives:* Backend environment contains `cryptography` 47.0.0 (`cryptography.x509`, `cryptography.hazmat.primitives.serialization.pkcs7`).
- **Gaps to Implement:**
  1. *Visual Electronic Signatures:* Support drawing signatures (vector strokes), typing signatures (rendered as formatted text overlay), and importing signature images (PNG/JPEG) with interactive placement `(x, y, width, height)` on selected pages.
  2. *Cryptographic Digital Signatures:* Genuine ISO 32000-1 §12.8 certificate-based signing:
     - Generate `/Type /Sig` dictionary with `/Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached`.
     - Calculate accurate `/ByteRange [0, offset1, offset2, len2]`.
     - Formulate DER-encoded PKCS#7 / CMS detached signatures using private key and X.509 certificate chain.
     - Embed hex-encoded signature bytes into `/Contents <...>` placeholder.
     - Implement clean incremental updates (`%%EOF` preservation) so existing signatures are not corrupted.
  3. *Certificate Handling:* Parse PEM, DER, and PKCS#12 certificates, extract subject/issuer Common Name (CN), validity dates (`not_valid_before`, `not_valid_after`), and check expiration.
  4. *Signature Verification:* Verify `/ByteRange` integrity, recalculate document digest over signed byte ranges, extract signer certificate from PKCS#7, and verify cryptographic validity and tamper status (valid, modified, expired, untrusted).
  5. *Security Invariants:* Never log private keys or signing passwords; keep cryptographic secrets outside general logs and job metadata.

### B. Compare PDF (`compare-pdf`)
- **Current Status:** `planned` in `tool-catalog.json`.
- **Reusable Infrastructure:**
  - *Backend:* `pdf_extractor.py` (extracts text lines, glyph sequences, font sizes), `PdfDocumentInspectionService` (extracts page counts, dimensions, rotations, metadata).
  - *Mobile:* `PdfParser` (extracts page geometries and content tokens).
- **Gaps to Implement:**
  1. *Dual Document Job Lifecycle:* Accept two input PDFs (`original` and `comparison`). Ensure both documents are validated and neither is modified.
  2. *Structural Comparison:* Compare page counts, page dimensions, orientation, and metadata dictionaries.
  3. *Text Difference Engine:* Extract normalized text per page, compute line-by-line and token-level diffs using `difflib.SequenceMatcher`, classify changes as `added`, `removed`, `modified`, or `unchanged`, and calculate similarity scores (0.0 to 1.0).
  4. *Visual Layout Comparison:* Detect page dimension deltas, image count differences, and annotation shifts.
  5. *Structured Comparison Report:* Generate structured JSON diff reports and downloadable summary reports with side-by-side visualization.

### C. Advanced PDF Security Inspection
- **Current Status:** Basic encryption flag and shallow metadata exist in `PdfDocumentInspectionService`.
- **Reusable Infrastructure:**
  - `backend/app/engines/security/crypto.py` (detects `/Encrypt` dictionary, standard security handler).
- **Gaps to Implement:**
  1. *Permissions Mask Decoding:* Extract and decode the 32-bit `/P` permissions integer (printing, copying, content extraction, document modification, annotation authoring, form filling).
  2. *Active & Executable Content Discovery:* Scan for `/JavaScript` and `/JS` action dictionaries, `/Launch` actions, `/EmbeddedFiles` attachments, and `/URI` external links without executing them.
  3. *Digital Signature Audit:* Enumerate existing digital signature dictionaries and execute cryptographic verification on each.
  4. *Risk Classification:* Report detected active content with objective risk indicators (never execute scripts or launch commands; distinguish objective structural detection from anti-malware claims).

---

## 3. Dependency & Licensing Considerations

- **Backend Dependencies:**
  - `cryptography` (Apache-2.0 / BSD): Standard, battle-tested cryptographic library used for RSA/ECDSA key parsing, X.509 certificate inspection, and PKCS#7 signature building.
  - Python standard library: `difflib` (text diffing), `hashlib` (SHA-256 digest calculations), `re`, `struct`, `io`.
  - Zero AGPLv3 or GPL copyleft dependencies.
- **Website Dependencies:**
  - Next.js 14, React 18, Tailwind CSS, Lucide icons, Zod schemas, Vitest. Zero new external heavy packages required.
- **Mobile Dependencies:**
  - Flutter SDK, Dart pure-library implementation (`pointycastle` / Dart `crypto` or standard crypto helpers where applicable; pure Dart text diffing).

---

## 4. Implementation Plan & Execution Roadmap

```mermaid
flowchart LR
    subgraph Step1["1. Backend Engine"]
        S1["security/signatures.py<br/>(Sign, Verify, Certs)"]
        S2["security/comparison.py<br/>(Text Diff, Struct Diff)"]
        S3["security/inspection.py<br/>(Perms, Active Content)"]
    end

    subgraph Step2["2. API & Schemas"]
        E1["schemas/security.py"]
        E2["api/v1/endpoints/"]
        E3["standard_engine.py"]
    end

    subgraph Step3["3. Contracts & Sync"]
        C1["tool-catalog.json"]
        C2["openapi.yaml"]
        C3["validate_catalog.py"]
    end

    subgraph Step4["4. Web Workspace"]
        W1["sign-pdf-workspace"]
        W2["compare-pdf-workspace"]
        W3["security-inspection-panel"]
    end

    subgraph Step5["5. Mobile Engine"]
        M1["Dart signature service"]
        M2["Dart comparison service"]
        M3["Screens & Viewer Sheet"]
    end

    Step1 --> Step2 --> Step3 --> Step4 --> Step5
```

1. **Backend Engine Implementation:**
   - Create `backend/app/engines/security/signatures.py`: `PdfSignatureEngine`.
   - Create `backend/app/engines/security/comparison.py`: `PdfComparisonEngine`.
   - Create `backend/app/engines/security/inspection.py`: `PdfSecurityInspectionEngine`.
   - Update `backend/app/engines/adapters/standard_engine.py` for `sign-pdf` and `compare-pdf`.
2. **Backend Schemas & API Endpoints:**
   - Create `backend/app/schemas/security.py`.
   - Create `backend/app/api/v1/endpoints/signatures.py`, `comparison.py`, and `security.py`.
   - Register routers in `backend/app/api/v1/api.py`.
   - Write comprehensive backend tests in `backend/tests/test_phase12_signatures_comparison.py`.
3. **Contracts & Specification Synchronization:**
   - Update `contracts/tool-catalog.json`: set `sign-pdf` and `compare-pdf` to `available`.
   - Update `contracts/openapi.yaml`: declare paths and component schemas.
   - Update `scripts/validate_catalog.py`: include `sign-pdf` and `compare-pdf` in verified tools.
4. **Website Workspace Integration:**
   - Create `website/lib/schemas/security.ts`, `comparison.ts`, `signature.ts`.
   - Extend `StartupPdfApiClient` in `website/lib/api/client.ts`.
   - Create `website/components/workspace/sign-pdf-workspace.tsx`.
   - Create `website/components/workspace/compare-pdf-workspace.tsx`.
   - Create `website/components/workspace/security-inspection-panel.tsx`.
   - Integrate into `website/components/workspace/workspace-view.tsx`.
   - Write Vitest tests in `website/tests/phase12.test.ts`.
5. **Mobile Application Integration:**
   - Implement pure-Dart signature, comparison, and security inspection services.
   - Implement `SignPdfScreen` and `ComparePdfScreen`.
   - Enhance document viewer with security inspection.
   - Author Dart test suite in `mobile/test/services/phase12_signatures_comparison_test.dart`.
6. **Verification & Regression Testing:**
   - Run backend tests (100+ pytest tests), linting (Ruff), and type checking (Mypy).
   - Run website tests (Vitest), type checking (TSC), linting (ESLint), and production build.
   - Run contracts validation script.
   - Author `docs/phase-12-implementation.md`, `docs/phase-12-test-report.md`, and `docs/milestones/phase-12-report.md`.
