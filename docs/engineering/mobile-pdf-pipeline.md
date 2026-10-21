# Mobile PDF Pipeline & Local File Handling Architecture

**Document ID:** ARCH-MPP-001  
**Project:** Startup-PDF  
**Phase:** 3 of 14  
**Author:** Antigravity Mobile Architecture Team

---

## 1. Overview & Pipeline Philosophy

The Startup-PDF mobile application operates under a strict **Zero Network Egress** and **Non-Destructive File Pipeline** standard. All document manipulation executes exclusively on local device hardware within private sandbox boundaries. User files are treated as untrusted binary streams that must undergo rigorous structural and cryptographic validation before processing.

---

## 2. File Lifecycle & Pipeline Stages

```text
[ User File Selection ]
         │
         ▼
[ Stage 1: Ingress Validation ]
  ├── File existence & readability check
  ├── Size limit assertion (<= 100 MB)
  └── %PDF- magic byte verification (first 1024 bytes)
         │
         ▼
[ Stage 2: Scratch Workspace Isolation ]
  ├── Generate operation scratch directory: /tmp/startup_pdf_scratch/{opId}/
  ├── Sanitize source filename (strip path traversal, illegal characters)
  └── Copy source to isolated working copy (original file is NEVER modified)
         │
         ▼
[ Stage 3: Engine Execution ]
  ├── Capability check against active engine
  ├── Cooperative cancellation check (CancellationToken)
  └── ISO 32000-1 binary transformation (merge, split, extract, remove, rotate)
         │
         ▼
[ Stage 4: Output Generation & Deep Validation ]
  ├── Write binary bytes to safe non-colliding destination path
  ├── Verify output existence and non-zero byte size
  └── Re-parse generated output via engine (verify %PDF-, xref, and expected page count)
         │
         ▼
[ Stage 5: Ephemeral Scratch Purge ]
  ├── Delete /tmp/startup_pdf_scratch/{opId}/ in finally block
  └── User source document remains 100% intact
```

---

## 3. Security & Untrusted Input Protection

### 3.1 Filename Sanitization
Filenames received from platform pickers or intent filters are treated as untrusted:
- Directory traversal sequences (`..`, `/`, `\`) are stripped.
- Control characters (`\0` to `\x1f`, `\x7f`) are purged.
- Platform-illegal characters (`<`, `>`, `:`, `"`, `/`, `\`, `|`, `?`, `*`) are replaced with underscores.
- Maximum length is clamped to 80 characters.
- A valid `.pdf` extension is enforced.

### 3.2 Magic Byte & Header Validation
File extensions alone are never trusted. The pipeline reads the initial 1024 bytes of the file and verifies the `%PDF-` ASCII signature. Documents lacking this signature are immediately rejected with `PdfCorruptedError` before engine parsing begins.

### 3.3 Scratch Directory Isolation
All intermediate operations occur inside dedicated, randomly identified subdirectories:
`${baseTempDir}/startup_pdf_scratch/${operationId}/`
This guarantees that concurrent operations cannot collide or read each other's temporary working files.

### 3.4 Non-Destructive Source Guarantee
Source documents are opened exclusively in read-only mode (`openRead()`). The pipeline never deletes, modifies, or moves source documents. Scratch cleanup routines are strictly scoped to the `${baseTempDir}/startup_pdf_scratch/${operationId}/` directory.

---

## 4. Output Validation Standards

A PDF processing operation is never marked successful simply because a subprocess exited or a file was created. Every output document must satisfy:
1. **Physical Existence:** File exists on the local filesystem.
2. **Byte Boundary Check:** File size >= 64 bytes.
3. **Magic Byte Verification:** File begins with `%PDF-` header.
4. **AST Re-parse:** The engine re-opens and parses the written output file.
5. **Page Count Verification:** The output document's parsed page count must exactly equal the expected page count (e.g. `sum(inputPages)` for merge, `range.count` for extraction, `sourcePages - removed.count` for page removal).

Only after all 5 validation checks pass is a `PdfOperationResult` with `isValidated: true` returned to the application.

---

## 5. Typed Error Mapping

| Failure Condition | Typed Domain Error | User-Facing Message / Remediation |
| :--- | :--- | :--- |
| File missing or unreadable | `FileSystemError` | "Document could not be opened from device storage." |
| Truncated or corrupt bytes | `PdfCorruptedError` | "File is corrupted or does not conform to PDF format." |
| Encrypted document detected | `PdfPasswordRequiredError` | "Document is password-protected and requires decryption." |
| Invalid page index / syntax | `InvalidInputError` | "Specified page range is invalid or exceeds document bounds." |
| File exceeds 100 MB | `InvalidInputError` | "File exceeds maximum permitted size (100 MB)." |
| All pages marked for deletion | `InvalidInputError` | "Cannot delete all pages: at least one page must remain." |
| Operation unsupported | `UnsupportedOperationError` | "Tool is not supported by the active local engine." |
| User cancelled operation | `OperationCancelledError` | "Operation was cancelled by user." |
| Output failed re-parsing | `OutputValidationError` | "Generated document failed structural validation." |

---

## 6. Resource Disposal & Cleanup Policy

- All `File` handles and byte buffers are closed immediately after reading/writing.
- Operation scratch directories are cleaned up in `try...finally` blocks, guaranteeing cleanup upon success, error, or cancellation.
- The `PdfEngine.dispose()` method releases memory buffers and state upon provider termination.
