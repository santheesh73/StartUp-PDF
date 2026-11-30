# Startup-PDF — Phase 13 Pre-Implementation Audit
## Advanced PDF Optimization, Accessibility & Archiving

**Document ID:** AUD-PHASE-13-001  
**Project:** Startup-PDF  
**Target Phase:** Phase 13 of 14 — Advanced PDF Optimization, Accessibility & Archiving  
**Date:** 2026-11-25  
**Branch:** `feat/phase-13-optimization-accessibility-archiving`  
**License Compliance Target:** 100% Permissive (BSD-3-Clause, MIT, Apache-2.0). Zero AGPLv3/GPL copyleft exposure.

---

## 1. Executive Summary & Existing Architecture Findings

Startup-PDF has completed Phases 1–12 with an established, production-grade architecture spanning three target environments:
1. **Shared Product Contracts (`contracts/`):**
   - `contracts/tool-catalog.json`: Strictly defines 33 canonical tools across 8 categories.
   - `contracts/openapi.yaml`: Declares `/api/v1` REST endpoints for tool discovery, file upload, job lifecycle, and document intelligence.
   - `contracts/validate_catalog.py`: Automated contract validator asserting 33/33 canonical tools, routes, and execution modes.
2. **FastAPI Backend (`backend/`):**
   - Built on FastAPI, Pydantic v2, Python 3.11+, and permissive libraries.
   - `StandardPdfEngine`: Pure-Python ISO 32000-1 engine implementing page organization, repair, encryption/decryption (RC4-128/AES-128), redaction, invisible OCR text layers (`3 Tr`), capability-aware content overlays, interactive AcroForm appearance generation, explicit form flattening, detached PKCS#7 signatures, and structural PDF comparison.
   - `app/engines/pdf_utils.py`: Low-level tokenizer, balanced dictionary/array parser, string encoder/decoder, rotation coordinate mapper, and serializer.
   - `app/engines/intelligence/`: Document inspector, structural conformance validator, and metadata updater.
   - `app/engines/conversion/pdf_pdfa.py`: Initial converter injecting OutputIntents and XMP metadata with ISO 19005-1 namespaces.
3. **Flutter Mobile Application (`mobile/`):**
   - Built on Flutter (Dart 3.4+) with Riverpod state management.
   - Zero-external-PDF-package pure-Dart engine (`DartPdfEngine`, `PdfParser`, `PdfDocumentManipulator`, `PdfEditingService`, `PdfFormService`, `PdfSignatureService`, `PdfComparisonService`).
   - 18 tools verified for 100% offline mobile execution with zero cloud telemetry.
4. **Next.js Website Application (`website/`):**
   - Built on Next.js 14 (App Router), TypeScript, Tailwind CSS, Zod, and Vitest.
   - Strongly typed `StartupPdfApiClient` handling file uploads, asynchronous job polling, and direct document intelligence endpoints.
   - Dynamic workspace routing (`WorkspaceView`) supporting custom settings panels, preflight confirmation, and download handling.

---

## 2. Capability Audit: Current State vs Implementation Gaps

| Capability | Current Status | Reusable Infrastructure | Gaps & Implementation Plan |
| :--- | :---: | :--- | :--- |
| **Advanced PDF Compression (`compress-pdf`)** | Partially Implemented (Mobile has basic Flate; Backend missing from `StandardPdfEngine`) | `PdfDocumentManipulator.compressDocument`, `PdfDocumentInspectionService`, `pdf_utils.py` | Implement 4 compression profiles (`recommended`, `high_quality`, `maximum`, `custom`), Flate stream recompression, uncompressed stream compression, orphan object stripping, duplicate resource detection, image downsampling/recompression, quality preservation validation (page count, dimensions, text, forms, signatures), and honest size reduction reporting. |
| **PDF/A Archival Conversion (`pdf-to-pdfa`)** | Partially Implemented (Backend has baseline ISO 19005-1b injection; Mobile planned) | `PdfToPdfaConverter`, `DocumentOutputValidator.validate_pdfa` | Support PDF/A-1b, PDF/A-2b, and PDF/A-3b conformance profiles; OutputIntent `/GTS_PDFA1`, `/GTS_PDFA2`, `/GTS_PDFA3` dictionaries; XMP metadata stream normalization; prohibited interactive element sanitization (`/JavaScript`, `/Launch`, etc.); embedded files handling; integrate into Mobile and Website workspaces; ensure backward compatibility. |
| **PDF/A Conformance Validation** | Partially Implemented (Basic regex checks in `validators.py`) | `DocumentOutputValidator.validate_pdfa` | Build comprehensive standards-aware `PdfAValidationService` evaluating Header, Catalog OutputIntents, XMP metadata `pdfaid` namespace, font embedding status, color space restrictions, encryption prohibition, and return distinct statuses: `PASSED`, `FAILED`, `UNAVAILABLE`. |
| **PDF Accessibility Inspection** | Missing (Basic font/text extraction exists, but no tagged tree inspection) | `PdfDocumentInspectionService`, `PdfParser` | Build `PdfAccessibilityInspectionService` to inspect tagged PDF status (`/MarkInfo`, `/StructTreeRoot`), document title (`/Info`, XMP), document language (`/Lang`), logical structure tree, heading hierarchy (`H1`-`H6`), reading order, image alternative text (`/Alt`), table structure (`Table`, `TR`, `TH`, `TD`), form field labels (`/TU`), link descriptions. Classify findings into `Error`, `Warning`, `Informational`, `Not Evaluated`. |
| **PDF Accessibility Remediation** | Missing | `PdfMetadataService`, `PdfFormEngine`, `PdfEditingService` | Build `PdfAccessibilityRemediationService` to safely remediate missing document title, missing document language (`/Lang`), missing form field accessible tooltips (`/TU`), missing image alternative text (`/Alt`), without fabricating semantic hierarchy. Export as separate file and validate. |
| **Document Optimization Analysis** | Missing | `PdfDocumentInspectionService` | Build `PdfOptimizationAnalysisService` providing deep document breakdown (file size, image count, estimated image bytes, uncompressed streams, font resources, redundant objects, metadata size, signatures) and actionable, grounded recommendations. |

---

## 3. Detailed Technical Requirements

### A. Feature A — Advanced PDF Compression
1. **Profiles:**
   - `Recommended`: Balanced quality and size. Recompress streams with Flate level 9, deduplicate identical streams, strip orphan unreferenced objects, downsample high-res raster images to 150 DPI.
   - `High Quality`: Lossless stream compression, object cleanup, font/metadata preservation, zero image resolution degradation.
   - `Maximum Compression`: Aggressive Flate level 9, image downsampling to 96 DPI, JPEG recompression (quality 60), metadata cleanup, with clear UI warnings regarding lossy compression.
   - `Custom`: User-configurable parameters (`compressionLevel`, `downsampleImages`, `targetDpi`, `imageQuality`, `stripMetadata`, `removeUnusedObjects`).
2. **Quality & Invariant Preservation:**
   - Strict validation: page count, page dimensions, page rotations, extractable text, form fields, and annotations must remain identical.
   - Digital signatures: If `/Type /Sig` is detected, explicitly warn user that content optimization invalidates cryptographic signatures.
   - Actual metrics: Calculate true `originalSizeBytes`, `optimizedSizeBytes`, `bytesSaved`, and `percentChange`. If the file does not shrink, report honestly.

### B. Feature B — PDF/A Archival Conversion & Validation
1. **Supported Conformance Levels:**
   - PDF/A-1b (ISO 19005-1:2005 Level B)
   - PDF/A-2b (ISO 19005-2:2011 Level B)
   - PDF/A-3b (ISO 19005-3:2012 Level B)
   - Document clearly that Level A (PDF/A-1a, 2a, 3a) requires complete logical structure tags; untagged PDFs cannot be claimed as Level A without structural synthesis.
2. **Conversion Operations:**
   - OutputIntent dictionary injection (`/Type /OutputIntent /S /GTS_PDFA1` or `GTS_PDFA2` / `GTS_PDFA3`).
   - XMP metadata stream with `pdfaid:part` and `pdfaid:conformance` B.
   - Removal/disabling of prohibited interactive actions (`/JavaScript`, `/Launch`, `/Sound`, `/Movie`).
   - Non-encrypted document requirement.
3. **Validation & Reporting:**
   - Clear distinction between `Conversion Completed`, `Validation Passed`, `Validation Failed`, and `Validation Unavailable`.
   - Structural validation report with granular rule checks and severities.

### C. Feature C & D — PDF Accessibility Inspection & Remediation
1. **Inspection Scope:**
   - Tagged PDF (`/Marked true`, `/StructTreeRoot`)
   - Document title (non-empty, non-generic)
   - Document language (`/Lang` BCP-47 tag)
   - Heading structure (`H1` to `H6` hierarchy)
   - Image alternative text (`/Alt` attribute on `/Figure` or Image XObjects)
   - Table structure (`Table` with `TH` and `TD`)
   - Form field labels (`/TU` tooltips on AcroForm fields)
   - Link descriptions
2. **Remediation Capabilities:**
   - Set/update document title
   - Set/update document language
   - Add/update `/TU` user-facing labels on form fields
   - Add `/Alt` text to image structures
   - Strictly avoid fabricating semantic hierarchy.

### D. Feature E — PDF Optimization Analysis
- Inspect file size, image count, embedded font count, uncompressed streams, metadata size, redundant objects, form fields, and signatures.
- Produce grounded recommendations based on actual document properties.

---

## 4. Architectural Boundaries & Reusability
- **Engine Boundaries:**
  - `backend/app/engines/optimization/compression.py`: `PdfCompressionEngine`
  - `backend/app/engines/optimization/pdfa.py`: `PdfArchivalEngine` & `PdfAValidator`
  - `backend/app/engines/optimization/accessibility.py`: `PdfAccessibilityEngine`
  - `backend/app/engines/optimization/analysis.py`: `PdfOptimizationAnalysisEngine`
  - `backend/app/engines/adapters/standard_engine.py`: Integrate `compress-pdf` into supported tools.
  - `mobile/lib/services/pdf/optimization/`: Pure-Dart implementations for offline execution.
  - `website/components/workspace/`: Dedicated workspace components for `compress-pdf`, `pdf-to-pdfa`, accessibility, and optimization analysis.
- **Contract Integrity:**
  - Maintain canonical 33 tools and 8 categories in `contracts/tool-catalog.json`.
  - Update `contracts/openapi.yaml` with `/api/v1/optimization/*` endpoints.

---

## 5. Security, Privacy & Document Integrity
1. **Zero Unsolicited Telemetry:** Document optimization and analysis occur completely offline in mobile; backend processing uses ephemeral in-memory/scratch storage with automated cleanup.
2. **Cryptographic Protection:** Explicitly detect and warn users when optimization would break digital signatures.
3. **No Fake Compliance:** Clear disclaimers that accessibility inspection is heuristic and does not replace certified WCAG/PDF-UA audits; PDF/A validation results are verified against ISO specifications.
