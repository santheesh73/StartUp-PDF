# Open Source Dependency & Licensing Compliance

**Document ID:** SEC-LIC-001  
**Project:** Startup-PDF  
**Classification:** Legal & Architectural Governance  
**Approved by:** DevSecOps Architect & Principal Software Architect

---

## 1. Compliance Objectives

Startup-PDF is distributed under the permissive **MIT License**. To maintain total commercial freedom, avoid proprietary lock-in, and protect our users and contributors from inadvertent copyright infringement, all third-party dependencies and native engine binaries must comply with strict licensing boundaries.

---

## 2. License Tiers & Acceptance Criteria

### Tier 1: Permissive (Approved by Default)
- **Licenses:** MIT, Apache 2.0, BSD 2-Clause, BSD 3-Clause, ISC.
- **Rules:**
  - Allowed in mobile client, frontend website, backend runtime, and shared contracts.
  - License notices and copyrights must be preserved in source headers and bundled into third-party license acknowledgment screens in the mobile and web applications.
- **Core Components in this Tier:**
  - `Flutter / Dart SDK` (BSD 3-Clause)
  - `PDFium C++ Binaries` (Apache 2.0 / BSD 3-Clause)
  - `Next.js / React / TypeScript` (MIT)
  - `FastAPI / Starlette / Pydantic` (MIT)
  - `QPDF / pikepdf` (Apache 2.0 / MPL 2.0)
  - `Tesseract OCR` (Apache 2.0)

### Tier 2: Weak Copyleft (Conditionally Approved with Isolation)
- **Licenses:** LGPLv2.1, LGPLv3, MPL 2.0.
- **Rules:**
  - **Prohibited from static linking** inside the mobile application binary to avoid requiring reverse-engineering provisions.
  - **Permitted on the backend** only as dynamically linked shared libraries (`.so` / `.dll`) or isolated command-line subprocesses running in Docker containers.
- **Components in this Tier:**
  - `LibreOffice Headless` (LGPLv3 / MPL 2.0): Confined exclusively to isolated backend worker containers communicating via HTTP (Gotenberg bridge).

### Tier 3: Strong / Network Copyleft (STRICTLY PROHIBITED)
- **Licenses:** GNU GPLv2, GNU GPLv3, **GNU AGPLv3**.
- **Rules:**
  - **Zero Tolerance:** No AGPL or GPL code may be bundled into the mobile app, web frontend, or backend services.
  - Using AGPL software over a network triggers the requirement to disclose complete service source code.
- **Explicitly Rejected Engines:**
  - **MuPDF (Artifex):** AGPLv3. Rejected.
  - **Ghostscript (Artifex):** AGPLv3. Rejected.
  - **PyMuPDF (`fitz`):** AGPLv3. Rejected.

---

## 3. Dependency Inventory & License Verification

| Project Layer | Dependency / Engine | Stated License | Compliance Assessment |
| :--- | :--- | :--- | :--- |
| **Mobile** | Flutter Framework | BSD 3-Clause | Approved |
| **Mobile** | Riverpod (`flutter_riverpod`) | MIT | Approved |
| **Mobile** | GoRouter (`go_router`) | BSD 3-Clause | Approved |
| **Mobile** | PDFium Native Engine | Apache 2.0 | Approved |
| **Mobile** | Google ML Kit | Apache 2.0 | Approved |
| **Website** | Next.js / React | MIT | Approved |
| **Website** | Tailwind CSS | MIT | Approved |
| **Website** | Zod | MIT | Approved |
| **Backend** | FastAPI / Pydantic | MIT | Approved |
| **Backend** | Uvicorn | BSD 3-Clause | Approved |
| **Backend** | `pikepdf` / QPDF | Apache 2.0 | Approved |
| **Backend** | `pyHanko` | MIT | Approved |
| **Backend** | Tesseract OCR | Apache 2.0 | Approved |
| **Backend** | LibreOffice (Docker) | LGPLv3 / MPL 2.0 | Approved via container isolation |

---

## 4. Automated Compliance Audits

In subsequent CI phases:
1. `license-checker` will be added to the website build to enforce that no GPL/AGPL packages exist in the `node_modules` dependency graph.
2. `pip-licenses` will run against Python virtual environments to verify that backend wheels comply with Tier 1 and Tier 2 rules.
3. Mobile license credits screen will be automatically compiled from `flutter pub deps` and Flutter's built-in `LicenseRegistry`.
