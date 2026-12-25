# Startup-PDF Online Processing Security & Privacy Controls

**Document ID:** SEC-ONL-001  
**Project:** Startup-PDF  
**Phase:** 2 of 14 — Shared Product Contracts, Tool Catalog, Design System & API Boundaries  
**Date:** 2026-10-18  

---

## 1. Security Architecture & Threat Model

Online document processing introduces specific attack surfaces including malicious PDF polyglots, ZipSlip directory traversals, Server-Side Request Forgery (SSRF) in HTML converters, resource exhaustion (decompression bombs), and unintended document disclosure. This document details the defense-in-depth controls enforced across Startup-PDF.

---

## 2. Ingestion & File Validation Controls

1. **Magic Byte Verification:** File extensions are treated as untrusted hints. All uploaded files must match expected binary headers:
   - PDF: `%PDF-` (`0x25 0x50 0x44 0x46 0x2D`)
   - DOCX / XLSX / PPTX: `PK\x03\x04` (ZIP archive container)
   - Images: JPEG (`FF D8 FF`), PNG (`89 50 4E 47`), WEBP (`RIFF....WEBP`)
2. **Strict Size Limits:** Enforced at the reverse proxy (Nginx / Cloudflare) and application level (`MAX_UPLOAD_SIZE_BYTES = 50 MB`).
3. **Filename Sanitization:** Filenames are normalized to remove directory traversal characters (`../`, `..\`), control codes, and shell metacharacters before any filesystem interaction.
4. **Isolated UUID Scratch Spaces:** Files are saved to `/tmp/startup_pdf/{job_id}/{file_id}`. Jobs cannot read or manipulate files outside their assigned sandbox.

---

## 3. Engine Isolation & Subprocess Execution

1. **No Unsafe Shell Interpolation:** Subprocess calls (e.g. LibreOffice or QPDF) are executed using parameterized `exec` arrays without shell invocation (`shell=False`).
2. **LibreOffice Sandboxing:**
   - Headless LibreOffice runs inside a locked-down Docker container with read-only root filesystems, dropped capabilities (`CAP_DROP=ALL`), non-root user execution, and no network access (`--net=none`).
   - Macro execution is explicitly disabled via `--norestore --nofirststartwizard --nologo --headless`.
3. **HTML to PDF SSRF Mitigation:**
   - Headless Chromium operates in isolated sandbox mode.
   - Outbound network requests to private IP ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `127.0.0.0/8`, `169.254.169.254`) and `file://` protocol loads are blocked via network isolation.

---

## 4. Privacy & Data Handling Safeguards

1. **Zero Document Logging:** Document contents, form field values, user passwords, and private signing keys are strictly forbidden from application logs. Regex sanitizers (`PrivacySafeFormatter`) redact sensitive patterns in runtime logs.
2. **Cryptographic Temporary Access:** Output documents are accessed through signed, time-limited retrieval routes (`/api/v1/jobs/{job_id}/result`) with a 15-minute token TTL. No permanent public URLs exist.
3. **Automated Ephemeral Purge:** Janitor jobs permanently unlink input files, temporary working buffers, and result files immediately upon job completion or expiration (maximum 60 minutes).
4. **Encryption in Transit:** All client-server communication requires TLS 1.3 (with fallback to TLS 1.2, modern cipher suites only). Plaintext HTTP is rejected.
5. **Original File Preservation:** All transformations write to separate output files (`preservesOriginal: true`). Source documents are never mutated in place.

---

## 5. Truth in Privacy Claims

Startup-PDF avoids unsubstantiated marketing phrases:
- We do not claim "100% secure" or "military grade."
- We do not claim "zero data retention" without clarifying that files reside ephemerally in RAM or isolated scratch storage for up to 60 minutes while processing.
- Mobile local tools are advertised as offline-first because zero bytes leave the physical device during local execution.
