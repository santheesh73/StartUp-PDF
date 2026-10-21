# PDF Processing Engine Strategy & Decision Record

**Document ID:** ARCH-EDR-001  
**Status:** Approved & Implemented for Phase 3  
**Lead Evaluators:** Principal Software Architect, Senior Flutter Engineer, PDF Specialist

---

## 1. Executive Summary

Startup-PDF enforces a strictly decoupled, offline-first mobile engine architecture:
1. **Mobile Platform (Offline-First):**
   - **Primary Phase 3 Engine:** Pure Dart ISO 32000-1 Engine (`DartPdfEngine`), providing 100% offline document parsing, page-tree navigation, metadata resolution, encryption detection, and structural transformations (`merge-pdf`, `split-pdf`, `extract-pages`, `remove-pages`, `rotate-pdf`). Operates with zero native C++ compilation blockers, zero network egress, and zero external binary dependencies.
   - **Rendering & Rasterization Strategy:** Abstracted behind `PdfEngine.capabilities`. Vector-to-bitmap rasterization is honestly declared unsupported in pure Dart (`EngineCapability.rendering: false`) and requires a native PDFium FFI bridge (`libpdfium.so` / `PDFium.xcframework`) when pixel-exact rendering is requested.
   - **On-Device Vision & OCR:** Google **ML Kit Document Scanner / Vision** for camera acquisition and OCR layers (scheduled for Phase 4 & 5).
2. **Backend Platform (Online & Asynchronous):**
   - **`pikepdf`** (backed by C++ **QPDF**) as the primary engine for high-speed server-side manipulation, linear optimization, and structural repair.
   - **`ocrmypdf` / Tesseract 5** for backend OCR.
   - Headless containerized **LibreOffice** (Docker) for Office conversions.
3. **Strictly Rejected Engines:** **MuPDF** and **Ghostscript** remain permanently rejected due to their viral **GNU AGPLv3** copyleft licensing, which presents legal risks for commercial redistribution.

---

## 2. In-Depth Candidate Evaluations

### Candidate A: Pure Dart ISO 32000-1 Engine (`DartPdfEngine`)
- **License:** MIT / Apache 2.0 compatible (pure Dart in-tree implementation).
- **Mobile Support:** 100% platform-agnostic (runs identically on Android, iOS, Windows, macOS, Linux, and Web).
- **Opening & Parsing:** High-performance binary lexer and parser. Resolves cross-reference tables, indirect objects, catalogs, and recursive `/Pages` page trees.
- **Page Manipulation:** Full support for merging, splitting, page extraction, page removal, and page rotation without third-party dependencies.
- **Encryption Handling:** Detects password protection (`/Encrypt` dictionaries) and reports `PdfPasswordRequiredError` honestly.
- **Output Validation:** Automatically re-opens and parses generated output files to confirm `%PDF-` headers, cross-reference tables, and exact page counts.
- **Rendering Limitation:** Does not rasterize PostScript / Bézier glyphs to bitmap pixels without native rasterizer support.
- **Evaluation Status:** **Adopted as primary mobile engine foundation for Phase 3.**

### Candidate B: PDFium (Google / Chromium C++)
- **License:** Apache 2.0 / BSD 3-Clause.
- **Mobile Support:** Android (ARMv7, ARM64, x86_64) and iOS (arm64).
- **Rendering Quality:** Industry gold standard for pixel rasterization and anti-aliasing.
- **Trade-offs:** Adds ~15–25 MB binary footprint per architecture. Requires complex native build toolchains (CMake, NDK, Xcode).
- **Evaluation Status:** **Reserved as native rendering plugin bridge for visual page preview in Phase 4+ without replacing the pure Dart structural processing engine.**

### Candidate C: MuPDF (Artifex)
- **License:** **GNU AGPLv3**.
- **Fatal Blocker:** Viral copyleft requires entire application source code disclosure upon distribution.
- **Evaluation Status:** **Permanently Rejected.**

### Candidate D: pikepdf & QPDF (C++ / Python)
- **License:** Apache 2.0.
- **Role:** Backend server-side processing for high-throughput batch manipulation.
- **Evaluation Status:** **Approved for server-side online workspace.**

---

## 3. Technology Capability Matrix (Mobile Engine)

| Capability | Dart Engine Support | PDFium Bridge | Licensing / Security Risk |
| :--- | :---: | :---: | :--- |
| **Document Inspection & Metadata** | **Supported** | Supported | None (Apache 2.0 / MIT) |
| **Page Count & Tree Resolution** | **Supported** | Supported | None |
| **Password Encryption Detection** | **Supported** | Supported | None |
| **Merge PDF (`merge-pdf`)** | **Supported** | Partial | None (Zero network) |
| **Split PDF (`split-pdf`)** | **Supported** | Partial | None (Zero network) |
| **Extract Pages (`extract-pages`)** | **Supported** | Partial | None (Zero network) |
| **Remove Pages (`remove-pages`)** | **Supported** | Partial | None (Zero network) |
| **Rotate PDF (`rotate-pdf`)** | **Supported** | Supported | None (Zero network) |
| **Output Integrity Validation** | **Supported** | Supported | None |
| **Bitmap Page Rasterization** | *Unsupported* | **Supported** | Requires native binary bundling |
| **Lossy Stream Compression** | *Phase 4 Target* | Unsupported | None |
| **On-Device OCR** | *Phase 5 Target* | Unsupported | ML Kit privacy sandbox |

---

## 4. Phase 3 Architecture Decision

1. **Self-Contained Engine Core:** The mobile application uses `DartPdfEngine` directly behind the `PdfEngine` abstraction interface.
2. **Pluggable Architecture:** If a native PDFium dynamic library is compiled into the host app in future phases, it can be attached as a rendering adapter without altering domain models, file pipelines, or UI workflows.
3. **Honest Capability Declarations:** Engine capabilities are queried dynamically via `EngineCapabilityReport`. Unsupported features report actionable limitations rather than mocking success.
