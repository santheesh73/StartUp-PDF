# Phase 10 Security Hardening & Document Intelligence Audit

**Date**: October 2026  
**Auditor**: Principal PDF Processing & Security Architect  
**Scope**: OCR, PDF Repair, Encryption (`protect-pdf`), Authorized Decryption (`unlock-pdf`), Redaction (`redact-pdf`), Scan-to-PDF, and Document Security Hardening across Contracts, Backend, Website, and Mobile.

---

## 1. Executive Summary & Inventory

An exhaustive inspection of the Startup-PDF codebase was performed across all four repository pillars:
1. `contracts/` — Tool catalog, schemas, and OpenAPI specification.
2. `backend/` — FastAPI processing backend, engines, job lifecycle, storage, and security boundaries.
3. `website/` — Next.js 14 frontend workspace, dropzone, tool settings, and API client.
4. `mobile/` — Flutter mobile application, local tool catalog, and local execution pipelines.

### Current Status of Phase 10 Canonical Tools

| Canonical Tool ID | Catalog Status (Pre-Phase 10) | Backend Engine Wiring | Website UI Implementation | Mobile Implementation |
|---|---|---|---|---|
| `repair-pdf` | `planned` | Not wired (`ENGINE_UNDER_EVALUATION`) | Generic workspace placeholder | Catalog definition only |
| `unlock-pdf` | `in_development` | Not wired (`ENGINE_UNDER_EVALUATION`) | Password input placeholder | Catalog definition only |
| `protect-pdf` | `in_development` | Not wired (`ENGINE_UNDER_EVALUATION`) | Password input placeholder | Catalog definition only |
| `redact-pdf` | `in_development` | Not wired (`ENGINE_UNDER_EVALUATION`) | Canvas placeholder | Catalog definition only |
| `ocr-pdf` | `in_development` | Not wired (`ENGINE_UNDER_EVALUATION`) | Language dropdown placeholder | Catalog definition only |
| `scan-to-pdf` | `available` | Handled via Image-to-PDF converter | Multi-image dropzone / compile | Mobile camera integration contract |

---

## 2. Detailed Technical Audit by Subsystem

### 2.1 PDF Repair (`repair-pdf`)
- **Current State**: Catalog marked as `planned`. Backend returns `ENGINE_UNDER_EVALUATION`. No repair logic existed.
- **Engine Capabilities & Invariants**:
  - Many corrupt PDF documents in production suffer from truncated cross-reference tables (`xref`), corrupt `startxref` byte offsets, corrupt trailer dictionaries, or damaged object streams.
  - A sound repair engine must perform raw object scanning (`<n> <gen> obj ... endobj`), reconstruct the indirect object map, locate or reconstruct the document catalog (`/Type /Catalog`), rebuild the page tree (`/Type /Pages`), synthesize a clean standard cross-reference table, and write out a fully conforming ISO 32000-1 document.
  - **Limitations**: Irreversibly zeroed bytes, missing content streams, or completely scrambled bytes cannot be mathematically reconstructed. The tool must report `repaired_and_validated`, `recovered_with_warnings`, or `not_recoverable` without crashing or returning corrupted partial artifacts.

### 2.2 PDF Protection & Encryption (`protect-pdf`)
- **Current State**: Marked as `in_development`. No real cryptographic encryption was performed.
- **Security Vulnerabilities & Invariants**:
  - Passwords must NEVER be logged, leaked in correlation headers, stored in browser localStorage, or passed in query strings.
  - Encryption must adhere to ISO 32000-1 §7.6 (Standard Security Handler).
  - Algorithm 2 (Standard V2 R3 128-bit) and modern AES (Standard V4/V5) allow separate User (open document) and Owner (permissions) passwords, calculating `/O` and `/U` verification hashes and granular permission flags (`/P`).
  - Underlying stream content and string literals must be encrypted with the derived object encryption keys.
  - The output must be deep-verified: attempt to open without password must be rejected; correct password must decrypt and verify document structure.

### 2.3 PDF Unlock & Decryption (`unlock-pdf`)
- **Current State**: Marked as `in_development`. No decryption was executed.
- **Security Boundaries**:
  - Bypassing strong encryption via brute force or dictionary attacks is strictly prohibited by project principles.
  - The tool must take the authorized user password, verify it against the document's `/U` or `/O` encryption dictionary, derive the file encryption key, decrypt all streams and indirect objects, remove the `/Encrypt` dictionary, and emit a verified unencrypted ISO 32000-1 PDF.
  - Deep verification: Output must be re-parsed to confirm `/Encrypt` is removed and pages are fully accessible without credentials.

### 2.4 PDF Redaction (`redact-pdf`)
- **Current State**: Marked as `in_development`.
- **CRITICAL Vulnerability Warning**:
  - Drawing a black rectangle overlay over text is NOT redaction. The underlying text remains in the content stream, searchable, copy-pasteable, and extractable by any PDF parser or forensic tool.
  - True redaction requires permanently parsing content streams (`BT ... ET`, `Tj`, `TJ`), identifying text matrices and coordinates, completely stripping the matched glyphs/strings from the stream bytes, sanitizing annotations (`/Annots`), purging matching metadata (`/Info` and XMP metadata), and then drawing an opaque visual blackout indicator.
  - Must account for page rotation (`/Rotate` 0, 90, 180, 270) and coordinate system transformation (`MediaBox` / `CropBox`).

### 2.5 OCR PDF (`ocr-pdf`) & Scan-to-PDF (`scan-to-pdf`)
- **Current State**: Marked as `in_development`.
- **System Constraints**:
  - Tesseract native binary is not installed on standard host environment.
  - Faking OCR results is strictly prohibited.
  - Input inspection must determine whether a document has extractable text, image-only pages, or mixed content.
  - When OCR engine binary is not installed, the system must transparently report engine limitations (`OCR_ENGINE_UNAVAILABLE`), explain missing binaries/models, and offer text extraction or scanning without fabricating recognized text.
  - When image input or recognized text is provided, the searchable PDF generation engine must embed text with invisible rendering mode (`3 Tr`) positioned over the page image, preserving visual appearance while providing searchable text.

---

## 3. Dependency, Licensing & Environment Audit

- **Python Environment**: Python 3.14.3 on Windows.
  - Permissive pure-Python libraries: `cryptography`, `Pillow`, `hashlib`, `zlib`, `struct` are available.
  - Proprietary / Copyleft: PyMuPDF (`fitz`) is AGPLv3 — must NOT be bundled as core server dependency to protect commercial permissive compliance. Pure-Python ISO 32000-1 engine avoids AGPL copyleft viral obligations.
- **Node.js Environment**: Next.js 14, Vitest 2.1.9, TailwindCSS. All 90 tests pass.
- **Flutter Environment**: `flutter` and `dart` binaries are not present in PATH on the host runner. Mobile dart code is validated via contract tests and static schemas.
- **Sandbox Environment Constraints**:
  - Windows terminal sandbox restricts loopback TCP `127.0.0.1` binding, causing standard `socket.socketpair()` and thread `BlockingPortal` in Starlette `TestClient` to hang.
  - A compatibility test client and loopback bypass in `conftest.py` resolves this issue for in-process testing.

---

## 4. Phase 10 Action Plan

1. **Backend Engine Adapters**:
   - Implement `PdfRepairEngine`: object salvage, xref reconstruction, trailer synthesis, integrity verification.
   - Implement `PdfSecurityEngine`: ISO 32000-1 standard security handler, encryption, password verification, decryption, and authorized unlocking.
   - Implement `PdfRedactionEngine`: true content stream tokenization, text coordinate mapping, vector/text deletion, metadata sanitization, and verification.
   - Implement `OcrEngineAdapter`: document inspection (extractable text vs raster), searchable PDF text layer embedding, and engine status diagnostics.
2. **Backend Service & API Integration**:
   - Wire all 5 security tools into `StandardPdfEngine` and `JobService`.
   - Update job lifecycle handling for password parameters, redaction coordinates, and repair diagnostics.
3. **Frontend & Contracts**:
   - Update `contracts/tool-catalog.json` statuses to `available`.
   - Update `contracts/openapi.yaml` with job parameters and result metadata schemas.
   - Enhance website tool pages and workspace forms for Password, Redact coordinates, and Repair options.
4. **Verification & Testing**:
   - Run unit, integration, and security tests across all tools.
   - Run contracts validation and website Vitest suite.
