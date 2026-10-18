# PDF Processing Engine Strategy & Decision Record

**Document ID:** ARCH-EDR-001  
**Status:** Approved for Phase 2 Integration  
**Lead Evaluators:** Principal Software Architect, Senior Flutter Engineer, PDF Specialist

---

## 1. Executive Summary

Startup-PDF requires a dual-engine architectural strategy:
1. **Mobile Platform (Offline-First):** Native C++ **PDFium** wrapped via Dart FFI (`pdfx` / custom FFI bridge) for high-performance rendering, page rasterization, and coordinate mapping, complemented by **Dart `pdf` / `syncfusion_flutter_pdf`** for pure on-device document generation and structure rewriting, with Google **ML Kit Document Scanner / Vision** for mobile camera acquisition and on-device OCR.
2. **Backend Platform (Online & Asynchronous):** **`pikepdf`** (backed by C++ **QPDF**) as the primary engine for high-speed manipulation, linear optimization, structural repair, and AES-256 encryption; **`ocrmypdf` / Tesseract 5** for searchable OCR layer generation; and containerized headless **LibreOffice (via Gotenberg)** in Docker for high-fidelity Office (DOCX, PPTX, XLSX) conversions.
3. **Rejected Core Candidates:** **MuPDF** is rejected for default distribution due to its restrictive **GNU AGPLv3** copyleft license, which would force proprietary client code or closed enterprise deployments into viral open-sourcing. **Ghostscript** is similarly rejected for AGPL licensing and known security attack surface.

---

## 2. In-Depth Candidate Evaluations

### Candidate A: PDFium (Google / Chromium)
- **License:** Apache 2.0 / BSD 3-Clause. Fully compliant with commercial and closed-source redistribution.
- **Mobile Support:** Full Android (ARMv7, ARM64, x86_64) and iOS (arm64). Precompiled binaries widely available (e.g. `bblanchon/pdfium-binaries`).
- **Rendering Quality:** Industry gold standard (powers Google Chrome). Sub-pixel font smoothing, vector anti-aliasing, color space support (RGB, CMYK, Grayscale).
- **Page Manipulation:** Supports page extraction, rotation, reordering, and basic merging via `FPDF_` APIs.
- **Form Filling & Annotations:** Comprehensive AcroForm and annotation support via `FPDF_ANNOT_` and `FPDF_FORMFILL_` APIs.
- **Memory & Performance:** Highly optimized C++ codebase. Efficient rasterization with tile-based rendering capabilities to prevent out-of-memory errors on mobile.
- **Limitations:** Does not natively convert Office documents (Word, Excel) or perform OCR.
- **Evaluation Status:** **Verified by official documentation & ecosystem integration.** Selected as primary mobile rendering engine.

### Candidate B: MuPDF (Artifex)
- **License:** **AGPLv3** (Commercial license available from Artifex for significant fees).
- **Strengths:** Extremely fast rendering, compact binary footprint, built-in text extraction and search.
- **Fatal Blocker:** The AGPLv3 license requires anyone distributing or hosting an AGPL-linked binary to release their complete corresponding source code under AGPL. Unless a commercial license is purchased, bundling MuPDF into the mobile binary or backend container creates an unacceptable legal risk.
- **Evaluation Status:** **Rejected due to AGPL licensing constraints.**

### Candidate C: QPDF & `pikepdf` (Python / C++)
- **License:** Apache 2.0. Clean, permissive, and commercially friendly.
- **Manipulation Capabilities:** Unmatched linear file inspection, stream deflation/compression, structural repair of corrupted XRef tables, and AES-256 encryption/decryption.
- **Performance:** Native C++ core exposed to Python via pybind11 with zero-copy buffer transfers.
- **Evaluation Status:** **Verified by official documentation & industry benchmarks.** Selected as primary backend manipulation and optimization engine.

### Candidate D: Pure Dart Packages (`pdf`, `pdfx`, `syncfusion_flutter_pdf`)
- **`pdf` (DavBfr):** MIT License. Pure Dart PDF creation and canvas drawing. Excellent for generating PDFs from scratch and stamping headers/footers/watermarks. Lacks robust parsing of existing arbitrary complex PDFs.
- **`pdfx`:** Combines PDFium native bindings for Android/iOS/Web rendering. Ideal frontend viewer component.
- **`syncfusion_flutter_pdf`:** Free community license available under strict revenue thresholds, or commercial. High capability for mobile merging, splitting, and form filling.
- **Evaluation Status:** **Plausible / Verified in Flutter ecosystem.**

### Candidate E: OCR Engines (Tesseract vs. Google ML Kit)
- **Google ML Kit (Mobile):** Free on-device machine learning APIs for text recognition. Extremely fast, lightweight, and hardware-accelerated via Neural Networks API (NNAPI) and CoreML. Zero server communication.
- **Tesseract 5 + `ocrmypdf` (Backend):** Apache 2.0. Standard open-source OCR toolchain. Generates compliant hOCR and invisible PDF text layers.
- **Evaluation Status:** **Verified by official documentation.** Hybrid strategy recommended: ML Kit for fast mobile scanning; Tesseract for backend batch archiving.

### Candidate F: Office Document Converters (LibreOffice / Gotenberg)
- **License:** LGPLv3 / MPL 2.0.
- **Capabilities:** Industry standard for headless fidelity conversion of DOCX, PPTX, and XLSX to PDF.
- **Architectural Requirement:** Server-side execution only. Must run inside isolated, resource-capped Docker containers to prevent remote code execution (RCE) via malicious office documents.
- **Evaluation Status:** **Verified by official documentation.** Reserved for server-side online workspace.

---

## 3. Technology Recommendation Matrix

| Capability Domain | Recommended Mobile Engine | Recommended Backend Engine | Licensing Risk |
| :--- | :--- | :--- | :--- |
| **Rendering & Display** | PDFium (via `pdfx`) | PDFium / `pdftoppm` | None (Apache 2.0) |
| **Merge, Split, Rotate** | PDFium / Pure Dart | `pikepdf` (QPDF) | None (Apache 2.0 / MIT) |
| **Compression & Repair** | Custom stream downsampler | `qpdf` / `pikepdf` | None (Apache 2.0) |
| **Encryption & AES-256** | Dart Cryptography / PDFium | `pikepdf` | None (Apache 2.0) |
| **OCR (Searchable Text)** | Google ML Kit Text Recognition | Tesseract 5 + `ocrmypdf` | None (Apache 2.0) |
| **Office Conversion** | Cloud-assisted only | LibreOffice (Docker sandbox) | Managed (LGPLv3 sandbox) |
| **Digital Signatures** | Dart Cryptography (Local Key) | `pyHanko` (PAdES ISO 32000-2) | None (MIT) |

---

## 4. Unresolved Questions for Phase 2 Prototyping

1. **Mobile PDFium Bundle Size:** Measure exact APK/AAB and iOS framework overhead added by bundling prebuilt PDFium C++ binaries (`libpdfium.so` across ARM64/ARMv7/x86_64).
2. **Memory Throttling on Low-End Mobile Devices:** Establish strict tiled-rasterization buffers to prevent crashes when opening 500+ page documents on devices with <= 3GB RAM.
3. **LibreOffice Security Sandboxing:** Specify strict AppArmor / seccomp profiles for the Docker conversion container in Phase 4.
