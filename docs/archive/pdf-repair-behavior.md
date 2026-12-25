# Startup-PDF — PDF Repair Behavior & Recovery Architecture
## Phase 10 Document Recovery Specification

**Document ID:** DOC-SEC-REPAIR-001  
**Project:** Startup-PDF  
**Tool ID:** `repair-pdf`  
**Classification:** Security & Data Recovery  
**Status:** COMPLETE AND VERIFIED  

---

## 1. Overview & Operational Principles

PDF documents in transit, storage, or incomplete download states frequently suffer from structural corruption:
- Truncated or missing `%%EOF` markers.
- Corrupted byte offsets in classic `xref` sub-sections.
- Missing or malformed `/Pages` tree roots.
- Leading or trailing junk bytes prepended by email gateways or web proxies.
- Missing `/Root` catalog dictionaries.

`StandardPdfEngine` implements a best-effort structural reconstruction engine (`PdfRepairEngine` in `backend/app/engines/security/repair.py`) designed under strict non-destructive and defensive programming principles.

### Core Non-Negotiables:
1. **Never Overwrite Input:** Original corrupted files are never mutated; recovered streams are staged in isolated scratch workspaces.
2. **Defensive Parsing:** Irrecoverably truncated or zeroed files (e.g. random binary noise, 0-byte streams) fail gracefully with `status: not_recoverable` rather than raising uncaught exceptions or fabricating fake success.
3. **Deep Structural Validation:** Repaired outputs must satisfy ISO 32000-1 conformance: valid `%PDF-` magic header, clean indirect objects, sanitized `/Pages` tree, valid cross-reference table, trailer dictionary, `startxref`, and `%%EOF` marker.

---

## 2. Supported Recovery Scenarios

| Corruption Mode | Description | Recovery Mechanism | Output Status |
|---|---|---|---|
| **Corrupted XRef Offsets** | Byte offsets in the `xref` table point to incorrect stream positions or are replaced with garbage text. | Scans byte stream for all valid `\d+ \d+ obj` headers, calculates exact byte offsets, and builds a standard 10-digit ISO 32000-1 cross-reference table. | `repaired_and_validated` |
| **Missing Pages Root** | The document's `/Pages` catalog object is corrupt, missing, or has invalid `/Kids`. | Discovers all indirect objects containing `/Type /Page` (or having `/MediaBox` and `/Contents`), synthesizes a fresh `/Pages` object linking all salvaged page IDs, and updates the document catalog. | `repaired_and_validated` |
| **Leading Garbage Bytes** | Web proxies or download scripts prepend BOMs, headers, or ASCII text before the `%PDF-` header. | Scans for the first occurrence of `%PDF-` within the first 64KB, trims leading junk bytes, and normalizes byte offsets. | `recovered_with_warnings` |
| **Missing PDF Header** | Truncated document where the `%PDF-` header was stripped but indirect objects (`obj ... endobj`) exist. | Prepends a standard `%PDF-1.7` binary marker header and recalibrates all object offsets. | `recovered_with_warnings` |
| **Missing MediaBox** | Page objects lack explicit bounding boxes, causing viewers to reject rendering. | Injects standard Letter dimension MediaBox `[0 0 612 792]` into page dictionary. | `recovered_with_warnings` |
| **Random Binary / Non-PDF** | Completely corrupt, 0-byte, or plain-text input without any indirect objects. | Returns `status: not_recoverable` with explicit explanatory diagnostics. | `not_recoverable` |

---

## 3. Recovery Pipeline Workflow

```
[Corrupted PDF Input]
         │
         ▼
[1. Signature & Junk Byte Stripping]
         │───> (No 'obj' keywords anywhere) ──> Exit: not_recoverable
         ▼
[2. Indirect Object Lexing & Salvage]
         │───> Extract (id, generation, body) for all valid objects
         ▼
[3. Page Tree & Catalog Discovery]
         │───> Locate /Type /Page objects
         │───> (None found) ──> Heuristic: detect /MediaBox or /Contents
         ▼
[4. Structural Normalization & Tree Rebuild]
         │───> Synthesize missing /Pages tree root
         │───> Link all /Kids and assign /Parent pointers
         │───> Inject default /MediaBox if missing
         │───> Synthesize missing /Root catalog
         ▼
[5. Canonical ISO 32000-1 Serialization]
         │───> Write header: %PDF-1.7
         │───> Write all salvaged objects with exact offsets
         │───> Write continuous xref table (0 to N)
         │───> Write trailer dictionary with /Size and /Root
         │───> Write startxref offset and %%EOF
         ▼
[6. Output Invariant Validation]
         │───> Verify non-empty, header, trailer, %%EOF
         │───> Ensure pageCount >= 1
         ▼
[Repaired Document Artifact]
```

---

## 4. Verification Evidence

The repair pipeline is verified by unit and integration tests in `backend/tests/test_phase10_security.py`:
- `test_repair_corrupted_xref`: Proves repair of broken XRef offsets.
- `test_repair_missing_pages_root`: Proves synthesis of missing `/Pages` root dictionary.
- `test_repair_leading_junk_bytes`: Proves stripping of non-PDF bytes prior to `%PDF-`.
- `test_repair_unrecoverable_non_pdf`: Proves graceful `not_recoverable` handling for invalid payloads.
