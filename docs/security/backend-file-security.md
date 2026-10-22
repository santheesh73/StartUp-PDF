# Backend File Security & Abuse Prevention
## Input Validation, Traversal Defense, Resource Boundaries, and Privacy Invariants

**Document ID:** SEC-BFS-001  
**Project:** Startup-PDF  
**Phase:** 6 of 14 — Secure Online Processing Backend & API Integration  
**Date:** 2026-10-22  
**Author:** Application Security Engineer, DevSecOps Lead  
**Status:** IMPLEMENTED AND ENFORCED  

---

## 1. Threat Model & Security Controls

Processing untrusted PDF documents submitted by external clients introduces potential risks:
1. **Directory Traversal:** Malicious filenames containing `../` attempting to overwrite or access arbitrary host paths.
2. **Denial of Service (DoS):** Oversized uploads, recursive decompression bombs ("PDF zip bombs"), or infinite page-tree loops.
3. **Execution Injection:** Shell metacontrol characters embedded in filenames or parameters.
4. **Data Exposure:** Sensitive user documents accessible via predictable URLs or leaked into diagnostic logs.

---

## 2. Implemented Defense Invariants

### 2.1 Untrusted Filename Sanitization & Path Traversal Rejection
- **Zero Trust in Client Filenames:** Client-provided filenames are strictly treated as display metadata and are **never used as filesystem paths**.
- **Internal UUID Tokens:** Files are stored strictly under server-generated UUID names (`{file_id}.bin` or `{output_file_id}.pdf`).
- **Sanitizer Protocol (`sanitize_filename`):**
  - Extracts base name via `Path(filename).name`.
  - Purges null bytes (`\x00`), control characters (`[\x00-\x1f\x7f]`), and leading dots/slashes.
  - Clamps filename length to 255 characters.
  - Fallback to `document.pdf` if empty or whitespace.
- **Filesystem Sandbox Verification:** Storage paths are resolved and asserted via `path.resolve().is_relative_to(base_dir)`.

### 2.2 Content-Sniffing & Magic Byte Validation
- Content validation is never delegated to the client-supplied `Content-Type` header or file extension alone.
- Every uploaded document must pass `is_valid_pdf_content(content)`:
  - Minimum size check: `len(content) >= 32`.
  - Header inspection: `%PDF-` signature must exist within the initial 1024 bytes per ISO 32000-1 specifications.
  - Footer inspection: `%%EOF` marker must exist near the end of the byte stream.
  - Malformed, empty, or disguised non-PDF files are rejected with HTTP 400 (`EMPTY_FILE` or `INVALID_PDF`).

### 2.3 Resource Boundaries & Abuse Limits
- `MAX_UPLOAD_SIZE_BYTES` (default: 50 MB / 52,428,800 bytes): Uploads exceeding this threshold are immediately rejected with HTTP 413 (`FILE_TOO_LARGE`).
- `MAX_FILES_PER_JOB` (default: 10 files): Enforces batch bounds, rejecting requests with HTTP 413 (`TOO_MANY_FILES`).
- `MAX_PAGES_PER_JOB` (default: 500 pages): Enforces document complexity bounds to prevent resource exhaustion.
- `MAX_CONCURRENT_JOBS` (default: 4 concurrent operations): Enforced via `asyncio.Semaphore` to prevent CPU and memory saturation.
- `PROCESSING_TIMEOUT_SECONDS` (default: 60 seconds): Bounded asynchronous execution guarantees that hanging transformations are terminated and reported as `PROCESSING_TIMEOUT`.

### 2.4 Privacy & Redaction in Diagnostics
- Structured application logging utilizes `PrivacySafeFormatter` (`backend/app/core/logging.py`).
- Document binary contents, extracted text layers, user passwords, passphrases, and bearer tokens are automatically redacted via regex before output.
- Log entries record operational metrics (file size, duration, tool ID, correlation ID) without capturing sensitive user information.
