# Startup-PDF — Phase 12 Implementation Report
## Digital Signatures, PDF Comparison & Document Security

**Document ID:** IMPL-PHASE-12-001  
**Project:** Startup-PDF  
**Target Phase:** Phase 12 of 14 — Digital Signatures, PDF Comparison & Document Security  
**Date:** 2026-11-21  
**Branch:** `feat/phase-12-signatures-comparison-security`  
**License Compliance:** 100% Permissive (BSD-3-Clause, MIT, Apache-2.0, Cryptography). Zero AGPLv3/GPL copyleft exposure.

---

## 1. Executive Summary

Phase 12 of Startup-PDF delivers production-quality implementations for **Sign PDF (`sign-pdf`)**, **Compare PDF (`compare-pdf`)**, and **Document Security & Permissions Inspection (`/documents/security/inspect`)**, maintaining strict cross-platform parity across the FastAPI backend, Next.js web application, and Flutter mobile client.

In accordance with Startup-PDF's core engineering principles:
1. **Honest Cryptographic Transparency:** We clearly distinguish between electronic visual stamps (drawn vectors, typed text, uploaded marks) and genuine cryptographic digital signatures. Visual stamps alone provide zero document integrity or non-repudiation; digital signatures implement detached PKCS#7 CMS signatures with exact `/ByteRange` byte hashing and X.509 certificate validation.
2. **ISO 32000-1 §12.8 Conformance & Incremental Updates:** Digital signing appends new indirect objects, signature dictionaries (`/Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached`), and incremental cross-reference trailers referencing `/Prev <xref_offset>`, leaving original document bytes untouched.
3. **Private Key & Credential Protection:** Private keys, certificates, and passphrases are handled exclusively in-memory during signature generation. Private keys are never written to disk, stored in databases, or logged in application traces.
4. **Active Content Safety:** Security inspection scans raw streams and AST dictionaries for active executable content (`/JavaScript`, `/Launch`, `/EmbeddedFiles`, `/URI`) **strictly without executing any scripts, commands, or macros**.
5. **Offline Mobile Parity:** Mobile operations execute 100% locally via a pure-Dart ISO 32000-1 engine without network dependencies or cloud fallbacks.
6. **Contract Catalog Synchronization:** All 33 canonical tools and 8 categories remain strictly intact and verified across both platforms.

---

## 2. Feature A — Sign PDF (`sign-pdf`)

### 2.1 Visual Electronic Signatures
- **Signature Modes:**
  - *Drawn Signatures:* Captures vector stroke coordinates via interactive HTML5 / Flutter gesture canvases and renders clean vector path operations (`m ... l S`) with customized stroke color and line width.
  - *Typed Signatures:* Typeset using Standard-14 Type 1 font references (`/Helvetica`, `/Helvetica-Bold`) with automated subtext metadata indicating the signer's name and signature date.
  - *Image Signatures:* Transparent PNG/JPEG image embeds scaled with aspect-ratio preservation.
- **Coordinate Space Placement:**
  - Normalized Cartesian coordinate system `(x, y)` supporting multi-page placement (Page 1..N) and common preset positions (Bottom-Right, Bottom-Left, Center).

### 2.2 Genuine Cryptographic Digital Signatures
- **Structure & Standard:** Conforms to ISO 32000-1 §12.8 and Adobe Detached PKCS#7 signatures (`/SubFilter /adbe.pkcs7.detached`).
- **Cryptographic Digest Calculation:**
  - In detached signing, the signature dictionary allocates a fixed hex placeholder (e.g. 8192 characters / 4096 bytes) for `/Contents <...000...>`.
  - The byte range is divided into two continuous segments: `[0, byte1_len, byte2_start, byte2_len]`, covering the entire file *except* the hex angle brackets containing the signature.
  - Raw SHA-256 digests are computed strictly over the byte slices designated by `/ByteRange`.
- **PKCS#7 Binary Encoding (`pkcs7.PKCS7Options.Binary`):**
  - Standard PKCS#7 builders in `cryptography` default to S/MIME canonicalization (transforming `\n` to `\r\n`), causing digest mismatches in binary PDF files. Startup-PDF explicitly enables `pkcs7.PKCS7Options.Binary | pkcs7.PKCS7Options.DetachedSignature` to ensure 100% byte-exact digest reproduction.
- **Incremental PDF Updating:**
  - Rather than rewriting existing object streams (which would invalidate pre-existing digital signatures), the signature engine appends the `/Sig` dictionary and a new xref table / trailer referencing the previous xref via `/Prev`, preserving all previous signatures.
- **Ephemeral X.509 Certificate Generation:**
  - Provides `/signatures/certificate/self-signed` allowing developers and local testers to generate 2048-bit RSA keypairs and X.509 certificates with configurable common name and validity periods.

### 2.3 Cryptographic Verification Engine
- **ByteRange Integrity:** Validates that `byteRange[0] == 0`, `byteRange[1] > 0`, `byteRange[2] == byteRange[0] + byteRange[1] + hex_len`, and `byteRange[2] + byteRange[3] <= total_file_size`.
- **ASN.1 DER Sequence Boundary Extraction:** Extracts exact DER byte boundaries from hex-padded signature dictionaries, preventing OpenSSL ExtraData BER fallback warnings.
- **Tamper Detection:** Recalculates the SHA-256 digest over the `/ByteRange` bytes and compares it against the signed message digest inside the CMS AuthenticatedAttributes structure. Any post-signing tampering or bit-flips immediately triggers `is_valid=False`, `is_tampered=True`.
- **Post-Signature Modifications:** Detects when additional bytes are appended after the `/ByteRange` boundary (`total_size > byteRange[2] + byteRange[3]`).

---

## 3. Feature B — Compare PDF (`compare-pdf`)

### 3.1 Dual-Document Structural Comparison
- Compares Document 1 (Original) and Document 2 (Revised) across page count, file size, metadata dictionaries, and geometry.
- **Page Dimensions & Orientation:** Compares `/MediaBox` and `/CropBox` widths and heights, reporting deltas (`deltaWidth`, `deltaHeight`) and detecting page rotation changes (`/Rotate`).

### 3.2 Text Revisions & Diff Generation
- Extracts extractable text stream tokens per page across both documents.
- Applies line-by-line sequence matching (`difflib.SequenceMatcher` in Python, line matching in Dart) to categorize differences into:
  - `equal`: Unchanged lines.
  - `modified`: Replaced or altered lines.
  - `added`: Inserted lines.
  - `removed`: Deleted lines.
- **Similarity Percentage:** Calculates objective similarity percentage `(2 * matching_lines) / (total_lines_1 + total_lines_2) * 100.0`.
- **Identical Document Detection:** Categorizes documents as identical when page counts, text tokens, geometries, and image counts match 100%.

### 3.3 Printable PDF Comparison Report Generation
- Synthesizes a clean, single-page ISO 32000-1 PDF document containing:
  - Document comparison metadata (filenames, page counts, file sizes).
  - Overall similarity score badge.
  - Narrative summary.
  - Page-by-page audit table with diff counts and status codes.

---

## 4. Feature C — Document Security & Permissions Inspection (`/documents/security/inspect`)

### 4.1 ISO 32000-1 §7.6.3.2 32-bit `/P` Permissions Decoding
Decodes the standard 32-bit permissions bitmask:
- Bit 3 (Bit 2 0-indexed, 4): `canPrint` — Print document.
- Bit 4 (Bit 3 0-indexed, 8): `canModify` — Modify document contents.
- Bit 5 (Bit 4 0-indexed, 16): `canCopy` — Extract/copy text and graphics.
- Bit 6 (Bit 5 0-indexed, 32): `canAnnotate` — Add or modify text annotations.
- Bit 9 (Bit 8 0-indexed, 256): `canFillForms` — Fill existing interactive form fields.
- Bit 10 (Bit 9 0-indexed, 512): `canExtractAccessibility` — Extract text for assistive technologies.
- Bit 11 (Bit 10 0-indexed, 1024): `canAssemble` — Insert, rotate, or delete pages.
- Bit 12 (Bit 11 0-indexed, 2048): `canPrintHighQuality` — High-resolution printing.

### 4.2 Structural Active Content Discovery
Performs static token and AST scanning without script execution:
- `/JavaScript` and `/JS`: Detects embedded ECMAScript logic and counts occurrences.
- `/Launch`: Detects launch actions capable of triggering external binaries or shell commands.
- `/EmbeddedFiles` and `/EF`: Discovers attached documents or payloads.
- `/URI`: Discovers external web hyperlinks.
- `/OpenAction`: Detects actions executed automatically upon document opening.

### 4.3 Objective Risk Scoring & Verdict
Produces standardized risk findings categorized into `high`, `medium`, `low`, and `info` severities. Generates an `isSafeVerdict` indicator (`true` if no launch actions, active scripts, or tampered signatures are present).

---

## 5. Cross-Platform Parity Verification

| Dimension | Online Backend (FastAPI) | Website (Next.js) | Mobile (Flutter / Dart) |
|---|---|---|---|
| **Tools Verified** | 23 of 33 Tools | 23 Online Ready Tools | 17 Mobile Offline Tools |
| **Dual Verified** | 8 Tools | 8 Tools | 8 Tools |
| **Catalog Count** | 33 Tools, 8 Categories | 33 Tools, 8 Categories | 33 Tools, 8 Categories |
| **Visual Signing** | Vector strokes, typed, image | Interactive canvas & controls | Touch/stylus pad & controls |
| **Digital Signing** | PKCS#7 CMS Detached | API integration & cert helper | Dictionary scanning & inspection |
| **Comparison** | Text diffs + PDF report | Side-by-side diff viewer | Local line diffs + PDF report |
| **Security Inspection** | Decoded /P + Active scanner | Visual permission matrix & audit | Static parser & risk scoring |
| **Test Suite** | 122 Pytest (100% Pass) | 102 Vitest (100% Pass) | Full service & model unit tests |
| **Type Safety** | Mypy (0 issues across 67 files) | TypeScript (0 errors) | Strong typing & Result pattern |
| **Linter / Style** | Ruff (0 errors) | ESLint (0 errors) | flutter_lints clean |
