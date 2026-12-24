# Startup-PDF — Conversion Engine Selection & Legal Assessment
## Evaluation, Architectural Trade-offs & Licensing Rationale

**Document ID:** DOC-ENG-009  
**Project:** Startup-PDF  
**Subsystem:** Document Conversion Subsystem  
**Date:** 2026-10-24 (Office engines revised 2026-12-24)  
**Status:** APPROVED & RATIFIED  

---

## 1. Context & Architectural Mandate

Document conversion systems frequently encounter severe legal, operational, and architectural hazards:
1. **Licensing Contamination (AGPLv3 / Copyleft):** Popular PDF conversion libraries (e.g. MuPDF, PyMuPDF, pdf2docx, Ghostscript) are licensed under GNU Affero General Public License (AGPLv3). Running these in a server-side SaaS environment legally compels the operator to open-source the entire backend infrastructure and all proprietary logic.
2. **Container Bloat & Startup Latency:** External office suites (LibreOffice / OpenOffice headless) require 1.2GB+ container footprints, Java runtimes, long cold-starts (3–5 seconds), and introduce recurring memory leaks and process crashes under high concurrency.
3. **Attack Surface & Uncontrolled Code Execution:** Legacy converters frequently execute unverified binary decoders, external font renderers, and uncontrolled HTTP resource fetches (SSRF), exposing production infrastructure to CVEs.
4. **Edge Device Limits:** Bundling full C/C++ rendering engines or Python runtimes into a Flutter mobile app results in prohibitive app sizes (150MB+), excessive battery drain, and app store rejection risks.

To satisfy the non-negotiable constraints of Startup-PDF, the architectural evaluation below establishes our engine selection decisions.

---

## 2. Evaluation Criteria

Candidate conversion engines were evaluated across nine rigorous dimensions:

1. **Conversion Accuracy:** Preservation of text streams, headings, paragraph flow, tables, images, and standard aspect ratios.
2. **Platform Compatibility:** Clean execution across Linux (Debian, Alpine), Windows Server, macOS, iOS, and Android.
3. **Licensing & Distribution Rights:** 100% permissive (MIT, Apache 2.0, BSD, PSF) with zero copyleft (GPL, AGPL) contamination risk.
4. **Offline Capability:** Feasibility of local edge execution on mobile without internet connectivity.
5. **Security & Sandboxing:** Absence of binary shell execution, zero arbitrary code injection, SSRF blocking, macro refusal, and path leak prevention.
6. **Resource Consumption:** Low baseline memory (<50MB per worker), zero heavy daemon dependencies, and fast startup (<50ms).
7. **Maintenance & Stability:** Free of abandoned native bindings; maintained against modern runtime specifications.
8. **Testability:** High deterministic unit testability using standard test frameworks (`pytest`, `vitest`).
9. **Integration Complexity:** Clean architectural boundary behind adapter interfaces (`BaseConverter`).

---

## 3. Candidate Engine Assessment Matrix

| Engine Option | Target Tools | Primary License | Pros | Cons / Disqualifiers | Decision |
|---|---|---|---|---|---|
| **PyMuPDF (fitz)** | `pdf-to-word`, `pdf-to-image` | **AGPLv3** | High rendering fidelity, fast text extraction | **DISQUALIFIED.** AGPLv3 forces total proprietary source code disclosure when operated over a network service. | **REJECTED** |
| **pdf2docx** | `pdf-to-word` | **GPLv3 / AGPLv3** | Table and font reconstruction | **DISQUALIFIED.** Relies directly on PyMuPDF (AGPLv3). Viral copyleft license conflicts with permissive distribution goals. | **REJECTED** |
| **Ghostscript** | `pdf-to-pdfa`, `pdf-to-jpg` | **AGPLv3 / Commercial** | Standardized PDF/A conversion | **DISQUALIFIED.** Requires expensive commercial licensing or AGPLv3 source release; frequent CVEs in PostScript interpreter. | **REJECTED** |
| **LibreOffice Headless (soffice)** | `word-to-pdf`, `powerpoint-to-pdf`, `excel-to-pdf` | **MPL 2.0** | Real layout engine: fonts, images, charts, Unicode, legacy `.doc`/`.ppt`/`.xls` | Larger container image. The earlier concerns are addressed by one short-lived process per job (no UNO socket, no daemon, no Java); small documents convert in under a second. | **SELECTED (2026-12-24)** |
| **pdfplumber + pypdfium2** with **python-docx / python-pptx / openpyxl** | `pdf-to-word`, `pdf-to-powerpoint`, `pdf-to-excel` | **MIT** / **BSD-3-Clause, Apache 2.0** | Exact word positions, fonts and ruling lines; real tables, headings, lists and images | Layout is inferred, because a PDF has no paragraphs or tables | **SELECTED (2026-12-24)** |
| **Tesseract OCR / pytesseract** | `ocr-pdf`, scanned PDF | **Apache 2.0** | Industry standard optical character recognition | Requires external C++ binaries (`tesseract`) and language training data (~50MB per language). | **ASSIGNED TO PHASE 10 (OCR Focus)** |
| **Permissive Pure Python OpenXML & ISO 32000-1 Engine** | `jpg-to-pdf`, `html-to-pdf`, `pdf-to-markdown`, `pdf-to-pdfa`; text-only fallback for Office to PDF when LibreOffice is missing | **PSF / MIT (Standard Library)** | 100% permissive licensing, zero external binaries, instantaneous startup (<10ms), minimal memory footprint (<15MB), zero network dependencies, strict SSRF/macro security guards, completely portable. | Advanced desktop formatting (e.g. complex font kerning, nested smart shapes, 3D charts) is approximated into standard flow and grid structures. | **SELECTED & RATIFIED** |
| **DartPdfEngine (Flutter Mobile)** | `jpg-to-pdf`, `pdf-to-jpg` | **Apache 2.0 / MIT** | Runs 100% offline on device; zero network calls; lightweight APK overhead (<4MB). | Complex office conversions not feasible locally on device. | **SELECTED & RATIFIED** |

---

## 4. Selected Engine Architecture

### 4.1 Backend Engine: `app.engines.conversion.*`
- **Office to PDF (`libreoffice.py`, `office_input.py`):** Each job starts its own headless LibreOffice process with a fresh profile, a private temporary directory and an empty environment. The process group is killed when the job is cancelled or times out. If LibreOffice is not installed, the previous text-only conversion runs instead and the result carries a `reduced_fidelity` warning. `GET /api/v1/health` reports this as `office_to_pdf: not_configured`.
- **PDF to Office (`pdf_layout.py`):** Extracts words, rulings and images once, rebuilds lines, columns, paragraphs, headings, lists, tables and figures, and hands that model to a small writer per format.
- **Office input security:** VBA macros, password-protected files and zip bombs are refused. External references (linked images, templates, workbooks, `aFChunk`) are removed before LibreOffice opens an OpenXML file; ordinary hyperlinks stay. The LibreOffice profile disables macros and link updates. Where the kernel permits unprivileged network namespaces, the process also runs without any network; Docker's default seccomp profile usually blocks this, so restrict the container's outbound network too.
- **ISO 32000-1 PDF Compilation:** Implemented in pure Python byte stream generators. Directly constructs indirect objects, xref tables, trailers, catalog objects, and content streams with Type 1 font mappings (Helvetica, Helvetica-Bold).
- **Security Sandboxing:**
  - `html_pdf.py` enforces a strict streaming parser (`SecureHtmlContentParser`). Disallows all outbound HTTP/HTTPS connections, local `file://` URIs, private subnets (RFC 1918), loopback (`127.0.0.1`), and cloud metadata (`169.254.169.254`).
  - `docx_pdf.py` inspects PKZIP entry namelists and immediately refuses conversion with `SecurityViolationError` if `word/vbaProject.bin` or embedded macros are detected.
- **Long-Term Archival (PDF/A-1b):** Injects standardized `/OutputIntents` dictionary (sRGB IEC61966-2.1) and ISO 19005 `pdfaid:part="1"` `pdfaid:conformance="B"` XMP metadata streams, while purging prohibited dynamic JavaScript and Launch dictionaries.

### 4.2 Mobile Edge Engine: `DartPdfEngine`
- `jpg-to-pdf` and `pdf-to-jpg` are compiled directly in Dart for Flutter on iOS and Android.
- Mobile performs 100% on-device image decoding and rasterization, preserving privacy and bandwidth.
- Unverifiable office conversions are marked `unavailable` on mobile, maintaining clear UX expectations without false promises.

---

## 5. Licensing & Commercial Distribution Compliance

All components adopted for document conversion comply with permissive commercial licensing standards:
- **Backend Dependencies:** FastAPI, Uvicorn, Pydantic, python-multipart, lxml (MIT / BSD-3-Clause).
- **PDF to Office:** pdfplumber, pdfminer.six, python-docx, python-pptx, openpyxl (MIT); pypdfium2 with PDFium (BSD-3-Clause / Apache 2.0).
- **Office to PDF:** LibreOffice (MPL 2.0), run unmodified as a separate program.
- **Client Code:** Next.js, React, Tailwind CSS, Lucide (MIT).
- **Mobile Code:** Flutter SDK, Dart packages (BSD-3-Clause / Apache 2.0).

No GPLv3, AGPLv3, or proprietary commercial runtimes have been introduced into the repository.
