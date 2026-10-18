# Startup-PDF

> **Privacy-first, offline-capable PDF productivity platform.**

Startup-PDF is an open, modular PDF platform designed with two distinct user experiences:
1. **Mobile Application (Flutter / Dart):** An offline-first mobile app that processes PDF documents strictly locally on the user's device.
2. **Website & Online Workspace (Next.js / TypeScript):** A browser-based web workspace providing interactive PDF utilities, status tracking, and download capabilities for users requiring web workflows.
3. **Processing Backend (FastAPI / Python):** An optional, decoupled REST API service powering server-side PDF operations, heavy conversions, and asynchronous tasks. Mobile local tools do **not** depend on this backend.

---

## Architecture Principles

1. **Local-First Execution:** Mobile operations must work without network access.
2. **No Silent Fallback:** Failed local operations must never upload documents behind the user's back.
3. **Platform Separation:** Mobile, website, and backend maintain independent builds, dependencies, and lifecycles.
4. **Shared Contracts:** Versioned OpenAPI specifications and JSON schemas define all cross-platform contracts.
5. **Engine Abstraction:** PDF processing logic is strictly isolated behind abstract engine interfaces.
6. **Integrity & File Safety:** Source files are immutable; processing always generates safe temporary outputs.
7. **Privacy by Design:** Zero logging of customer document contents, metadata passwords, or telemetry.

---

## Repository Structure

```text
Startup-PDF/
├── mobile/          # Flutter mobile application (Offline-first, iOS & Android)
├── website/         # Next.js 14+ App Router web application & workspace
├── backend/         # FastAPI Python 3.11+ processing service
├── contracts/       # OpenAPI specifications and canonical 33-tool JSON catalog
├── docs/            # System architecture, engine evaluations, security, and milestones
├── .github/         # Automated CI workflows
└── .env.example     # Non-sensitive configuration template
```

---

## Getting Started

### 1. Mobile Application (Flutter)
```bash
cd mobile
flutter pub get
flutter analyze
flutter test
flutter run
```
See [mobile/README.md](file:///d:/Projects/Startup-PDF/mobile/README.md) for details.

### 2. Website (Next.js)
```bash
cd website
npm install
npm run lint
npm run build
npm run dev
```
See [website/README.md](file:///d:/Projects/Startup-PDF/website/README.md) for details.

### 3. Backend (FastAPI)
```bash
cd backend
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On macOS/Linux:
source .venv/bin/activate

pip install -e .
pytest
uvicorn app.main:app --reload --port 8000
```
See [backend/README.md](file:///d:/Projects/Startup-PDF/backend/README.md) for details.

---

## Documentation Index

- **Architecture:** [docs/architecture/overview.md](file:///d:/Projects/Startup-PDF/docs/architecture/overview.md)
- **Data Flows:** [docs/architecture/data-flow.md](file:///d:/Projects/Startup-PDF/docs/architecture/data-flow.md)
- **Security Boundaries:** [docs/architecture/security-boundaries.md](file:///d:/Projects/Startup-PDF/docs/architecture/security-boundaries.md)
- **Environment Audit:** [docs/engineering/environment-audit.md](file:///d:/Projects/Startup-PDF/docs/engineering/environment-audit.md)
- **PDF Engine Evaluation:** [docs/engineering/pdf-engine-decision.md](file:///d:/Projects/Startup-PDF/docs/engineering/pdf-engine-decision.md)
- **33-Tool Feasibility Matrix:** [docs/engineering/tool-feasibility-matrix.md](file:///d:/Projects/Startup-PDF/docs/engineering/tool-feasibility-matrix.md)
- **Privacy Model:** [docs/security/privacy-model.md](file:///d:/Projects/Startup-PDF/docs/security/privacy-model.md)
- **Dependency & Licensing:** [docs/security/dependency-licensing.md](file:///d:/Projects/Startup-PDF/docs/security/dependency-licensing.md)
- **Tool Inventory:** [docs/product/tool-inventory.md](file:///d:/Projects/Startup-PDF/docs/product/tool-inventory.md)
- **Phase 1 Completion Report:** [docs/milestones/phase-1-report.md](file:///d:/Projects/Startup-PDF/docs/milestones/phase-1-report.md)

---

## License

This project is licensed under the MIT License - see the [LICENSE](file:///d:/Projects/Startup-PDF/LICENSE) file for details.
