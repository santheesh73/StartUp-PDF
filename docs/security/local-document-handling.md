# Local Document Handling & Security Governance

**Document ID:** SEC-LDH-001  
**Project:** Startup-PDF  
**Phase:** 3 of 14  
**Author:** Antigravity Mobile Security Engineering Team

---

## 1. Security Architecture Principles

Local document handling in Startup-PDF is governed by five mandatory principles:
1. **Zero Silent Cloud Egress:** Supported local PDF operations (`merge-pdf`, `split-pdf`, `extract-pages`, `remove-pages`, `rotate-pdf`) execute 100% on-device. The processing pipeline does not import network clients and will never silently fallback to cloud servers upon error.
2. **Non-Destructive File Pipeline:** User original files are treated as read-only assets. Source documents are never deleted, renamed, or modified in-place.
3. **Strict Ephemeral Scratch Boundaries:** All intermediate and temporary artifacts reside in isolated, operation-specific scratch directories (`startup_pdf_scratch/{opId}/`) and are purged upon completion, failure, or cancellation.
4. **Untrusted Input Defense:** Filenames, MIME types, extensions, and PDF byte streams are treated as untrusted external inputs requiring strict sanitation and magic byte validation.
5. **Privacy-Safe Observability:** Passwords, private keys, raw file bytes, and document metadata are strictly excluded from debug and release logs.

---

## 2. Threat Model & Implemented Mitigations

### 2.1 Path Traversal (CWE-22)
- **Threat:** Malicious filename inputs such as `../../../../etc/passwd` or `..\..\Windows\System32\cmd.exe` attempting to write or read outside designated application directories.
- **Mitigation:** `LocalFilePipeline.sanitizeFileName()` strips all directory separators (`/`, `\`), traversal sequences (`..`), null bytes (`\0`), and control characters. All paths are resolved relative to a controlled base directory.

### 2.2 Malicious & Corrupted PDF Exploits
- **Threat:** Crafted PDF streams attempting to cause buffer overflows, infinite recursion in page trees, or unhandled exceptions.
- **Mitigation:**
  - File size bounded to safe upper ceiling (100 MB).
  - Pre-flight magic byte check (`%PDF-`).
  - Memory-safe Dart standard collections with explicit length boundaries.
  - Recursion depth guards when traversing `/Pages` trees.
  - Typed `PdfCorruptedError` wrapping all parsing failures without exposing stack traces to end users.

### 2.3 Accidental Data Loss (File Overwrites)
- **Threat:** Saving processed outputs over existing user documents without consent.
- **Mitigation:** `generateSafeOutputPath()` actively checks filesystem existence and appends incrementing collision indices (`_1.pdf`, `_2.pdf`) to guarantee that existing files are never overwritten.

### 2.4 Unintended Data Retention
- **Threat:** Accumulation of temporary working copies in device storage leaking user documents.
- **Mitigation:** `LocalFilePipeline.cleanupOperationArtifacts()` executes within a `try...finally` block at the end of every workflow, deleting the operation scratch folder immediately.

### 2.5 Credential & Content Leakage in Telemetry
- **Threat:** Accidental logging of user passwords, file paths, or document contents.
- **Mitigation:** `AppLogger` automatically filters and redacts patterns matching passwords, tokens, or raw byte arrays before emitting debug output.

---

## 3. Password Protection & Cryptographic Policy

- When an `/Encrypt` dictionary is detected in the PDF trailer or object table, the engine immediately halts and returns `PdfPasswordRequiredError`.
- The engine does NOT attempt insecure brute-force attacks or proprietary decryption bypasses.
- Password-unlocking tools (`unlock-pdf`) will require explicit user password entry and run isolated in Phase 11.

---

## 4. Platform Storage & Permission Denials

- Platform permission denials (e.g. read access denied by Android Scoped Storage or iOS App Sandbox) are captured as `PermissionDeniedError` with clear, actionable remediation messages for the user.
