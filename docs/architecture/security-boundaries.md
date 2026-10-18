# Security Boundaries & Threat Modeling

**Document ID:** SEC-THR-001  
**Project:** Startup-PDF  
**Classification:** DevSecOps Architectural Standard  
**Phase:** 1 of 14

---

## 1. Trust Boundaries

```text
[Untrusted Client / Web Browser / Mobile Input]
                    │
                    ▼  (Boundary 1: Network & TLS Encryption)
[FastAPI Web Ingress / Pydantic Request Validation]
                    │
                    ▼  (Boundary 2: Storage Sandbox / Unprivileged User)
[Temporary Scratch Workspace: /storage/temp/{UUID}/]
                    │
                    ▼  (Boundary 3: Process Isolation & Resource Limits)
[PDF Manipulation Engine: pikepdf / PDFium / LibreOffice]
```

---

## 2. Threat Analysis & Mitigations

### 2.1 Untrusted PDF Inputs
PDF files are complex compound document formats containing embedded streams, JavaScript actions, fonts, raster images, and cross-reference tables. Attackers often craft malicious PDFs to exploit buffer overflows or parser vulnerabilities.
- **Mitigation:**
  - **JavaScript Disabling:** Embedded PDF JavaScript execution (`/JS`, `/JavaScript` dictionary entries) is stripped or disabled by default across all engines.
  - **Deep Purge Redaction:** Redaction tools must eradicate underlying vector streams and text objects, not simply overlay black rectangles.
  - **Magic Byte Validation:** Files claiming to be PDFs must verify the `%PDF-` header magic bytes within the first 1024 bytes; extension checks alone are insufficient.

### 2.2 Resource Exhaustion & Denial of Service (DoS)
- **Upload Size Ceiling:** Hard ceiling of 50 MB per file, enforced at both the Next.js client level and FastAPI server ingress before reading file bodies into memory.
- **Decompression Bombs:** Flate/LZW compressed streams with pathological compression ratios are monitored; decompression is aborted if uncompressed memory exceeds 200 MB.
- **Process Memory Limits:** Conversion workers run with strict `cgroups` / memory caps (e.g., maximum 512 MB per worker).

### 2.3 SSRF & Malicious Network Access (HTML-to-PDF / Office Converters)
- **Mitigation:**
  - Headless Chromium and LibreOffice workers operate with network access completely disabled via network namespaces or Docker `--network none`.
  - Resolution of `localhost`, `127.0.0.1`, `169.254.169.254` (cloud metadata service), and internal subnet ranges is strictly blocked.

### 2.4 Privacy-Safe Logging & Credentials
- **Password Protection:** Decryption passwords entered by users to open protected PDFs are held purely in memory during the cryptographic operation.
- **Log Sanitization:** `AppLogger` (Dart) and `PrivacySafeFormatter` (Python) use regular expression interceptors to redact `password=`, `token=`, and `secret=` parameters before log records reach standard output.
- **Document Text:** The contents of customer PDF documents are never written to application logs.

### 2.5 Output File Validation
A tool cannot be marked successful merely because an external command exited with return code 0.
- **Verification Rule:** Output validation must verify:
  1. The output file exists and has size > 100 bytes.
  2. The file starts with `%PDF-` and terminates with standard `%%EOF`.
  3. The PDF cross-reference table is parseable and valid.

---

## 3. Temporary File Retention Policy

1. All temporary files generated during processing are written to isolated directories keyed by a cryptographically random UUID (`/storage/temp/{job_id}/`).
2. Directory permissions are set to `0700` (readable/writable only by the worker user).
3. Temporary folders are hard deleted immediately upon successful download, user cancellation, or after a maximum retention threshold of 60 minutes.
