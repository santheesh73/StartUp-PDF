# Startup-PDF — Redaction Security Model & Content Purging
## Phase 10 Document Redaction Specification

**Document ID:** DOC-SEC-REDACT-001  
**Project:** Startup-PDF  
**Tool ID:** `redact-pdf`  
**Classification:** Information Security & Content Sanitization  
**Status:** COMPLETE AND VERIFIED  

---

## 1. Redaction Threat Model & Core Invariant

### The Visual Overlay Vulnerability:
A common critical vulnerability in naive PDF redaction implementations is merely drawing a black rectangle (`0 0 0 rg ... re f`) on top of text while leaving the underlying text stream operators (`(...) Tj`, `[...] TJ`) intact in the content stream. In such vulnerable files, any user can easily recover the "redacted" text via:
- Highlighting and copying to clipboard.
- Running standard PDF text extraction (`pdftotext`, Python `pypdf`, `grep`).
- Inspecting the raw uncompressed content stream.

### Startup-PDF Redaction Invariant:
**Redaction must permanently delete the underlying text characters, glyph instructions, and text operators from the content stream bytes.** Visual blacking-out is performed *in addition* to structural data purge, never as a substitute for it.

---

## 2. Redaction Architecture & Implementation

`PdfRedactionEngine` in `backend/app/engines/security/redaction.py` implements a four-stage purge pipeline:

```
[Target Terms & Regions]
           │
           ▼
[Stage 1: Content Stream Decomposition]
   - Parses all indirect objects
   - Identifies page content streams
   - Decompresses /FlateDecode zlib streams
           ▼
[Stage 2: Text Operator Purge]
   - Scans text streams for literal string operators: (Term) Tj
   - Scans kerning array operators: [(Te) 10 (rm)] TJ
   - Replaces matched term sequences with whitespace padding
     or removes the instruction entirely
           ▼
[Stage 3: Visual Mask & Blackout Overlay]
   - Injects black rectangle drawing operators:
     q 0 0 0 rg {x} {y} {w} {h} re f Q
   - Ensures visual representation clearly shows redaction
           ▼
[Stage 4: Metadata & Auxiliary Sanitization]
   - Sanitizes /Title, /Author, /Subject, /Keywords in /Info
   - Purges target terms from XMP metadata packets
           ▼
[Stage 5: Deep Post-Redaction Verification]
   - Re-inspects serialized output stream
   - Re-decompresses all flate streams
   - Asserts: target terms DO NOT EXIST anywhere in output
   - Raises RedactionError if any remnant is detected
```

---

## 3. Metadata and Auxiliary Document Purging

In addition to page content streams, sensitive information frequently leaks through auxiliary structures:
1. **Document Info Dictionary:** `/Title`, `/Author`, `/Subject`, `/Keywords`, and `/Producer` entries are inspected and replaced with `[REDACTED]`.
2. **XMP Metadata Packets:** XML metadata elements (`dc:title`, `dc:creator`, `dc:description`, `pdf:Keywords`) containing target terms are scrubbed.
3. **Flate Stream Compression:** Streams are re-compressed after text operator purging; raw target tokens do not exist in either compressed or uncompressed bytes.

---

## 4. Verification Evidence

Verified by comprehensive unit tests in `backend/tests/test_phase10_security.py`:
- `test_redact_target_text_removes_underlying_content`: Proves term "TOP_SECRET_REDACT_ME" is completely absent from output bytes.
- `test_redact_with_bounding_box_region`: Proves injection of black rectangle drawing operators (`re f`).
- `test_redact_sanitizes_metadata_info_dictionary`: Proves scrubbing of metadata entries in the `/Info` object.
- `test_redact_missing_parameters_raises_error`: Proves strict parameter validation when neither terms nor regions are supplied.
- `test_standard_engine_redact_pdf`: Proves full vertical slice execution through `StandardPdfEngine`.
