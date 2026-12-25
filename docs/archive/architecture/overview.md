# Startup-PDF Technical Architecture Overview

**Document ID:** ARCH-OVR-001  
**Project:** Startup-PDF  
**Phase:** 1 of 14  
**Author:** Principal Software Architect

---

## 1. System Philosophy & Decoupled Boundaries

Startup-PDF is structured into three independent, loosely coupled systems united by version-controlled contracts:

1. **Flutter Mobile Application (`mobile/`):**
   - **Offline-First:** Performs PDF operations locally on iOS and Android devices.
   - **Independence:** Never requires an active network connection for core operations and never silently offloads failed tasks to a cloud server.
   - **Technology:** Dart, Flutter, Riverpod, GoRouter, native C++ PDFium FFI bindings, Google ML Kit.

2. **Next.js Online Workspace (`website/`):**
   - **Interactive Browser Workspace:** Provides zero-install PDF utilities, drag-drop processing, and real-time status reporting.
   - **Technology:** TypeScript, Next.js 14+ App Router, Tailwind CSS, Zod schema validation.

3. **FastAPI Processing Backend (`backend/`):**
   - **Decoupled REST API:** Powers online workspace asynchronous processing jobs, heavy file format conversions (DOCX, PPTX, XLSX), and server-side OCR.
   - **Technology:** Python 3.11+, FastAPI, Pydantic v2, `pikepdf` (C++ QPDF), Tesseract 5, LibreOffice headless (in containerized sandbox).

4. **Shared Contracts & Specifications (`contracts/`):**
   - Versioned OpenAPI 3.1 (`openapi.yaml`), canonical JSON schemas (`schemas/`), and product tool catalog (`tool-catalog.json`).

---

## 2. High-Level Architecture Diagram

```mermaid
graph TB
    subgraph MobileDevice["Mobile Platform (iOS / Android)"]
        direction TB
        MobileUI["Flutter Presentation Layer (Riverpod + GoRouter)"]
        MobileDomain["Domain Models & Use Cases"]
        EngineInterface["PdfEngine Abstract Interface"]
        PDFiumAdapter["PDFium Native C++ FFI Adapter"]
        MLKitAdapter["Google ML Kit Scanner / OCR"]
        LocalFS["Device Sandboxed Storage (Private Scoped Storage)"]

        MobileUI --> MobileDomain
        MobileDomain --> EngineInterface
        EngineInterface --> PDFiumAdapter
        EngineInterface --> MLKitAdapter
        PDFiumAdapter --> LocalFS
        MLKitAdapter --> LocalFS
    end

    subgraph ContractsLayer["Contracts & Specification Boundary"]
        OpenAPISpec["OpenAPI 3.1 Contract (contracts/openapi.yaml)"]
        ToolCatalog["Canonical 33-Tool Catalog (contracts/tool-catalog.json)"]
        JSONSchemas["JSON Schemas (contracts/schemas/*.json)"]
    end

    subgraph WebPlatform["Website & Online Workspace (Next.js)"]
        direction TB
        WebUI["Next.js App Router (React Server & Client Components)"]
        ZodValidator["Zod Schema Validator (lib/schemas/job.ts)"]
        APIClient["Typed REST Client"]

        WebUI --> ZodValidator
        ZodValidator --> APIClient
    end

    subgraph BackendInfrastructure["Backend Processing Cluster (FastAPI)"]
        direction TB
        APIRouter["FastAPI Endpoints (/api/v1/health, /api/v1/jobs)"]
        PydanticValidation["Pydantic v2 Input & State Validation"]
        BackendEngineInterface["BackendPdfEngine Interface"]
        PikepdfAdapter["Pikepdf / QPDF Adapter"]
        TesseractAdapter["Tesseract 5 OCR Adapter"]
        LibreOfficeAdapter["LibreOffice Headless Adapter (Docker Sandbox)"]
        ScratchStorage["Isolated Scratch Storage (/storage/temp/UUID)"]

        APIRouter --> PydanticValidation
        PydanticValidation --> BackendEngineInterface
        BackendEngineInterface --> PikepdfAdapter
        BackendEngineInterface --> TesseractAdapter
        BackendEngineInterface --> LibreOfficeAdapter
        PikepdfAdapter --> ScratchStorage
        TesseractAdapter --> ScratchStorage
        LibreOfficeAdapter --> ScratchStorage
    end

    %% Decoupling boundaries
    APIClient -.->|"HTTP REST /api/v1 (JSON + Files)"| APIRouter
    WebUI -.->|"Validated by"| OpenAPISpec
    APIRouter -.->|"Implements"| OpenAPISpec

    %% Explicit offline boundary
    MobileDevice -.-x|"NO DEPENDENCY: Strictly Offline"| BackendInfrastructure
```

---

## 3. Key Architectural Boundaries

### 3.1 Strict Mobile Isolation
The mobile application retains its own standalone build system (`pubspec.yaml`, Gradle, Xcode) and internal domain logic. It communicates with local native libraries via Dart FFI and does **not** import or invoke backend network endpoints for local PDF tools.

### 3.2 Contract-First Web/Backend Integration
All communication between the Next.js web application and the FastAPI processing service is strictly bound by OpenAPI schemas. Changes to payload shapes or status fields must first be committed to `contracts/` and verified by automated schema tests before modifying application code.

### 3.3 Engine Abstraction Layer
Neither mobile UI widgets nor FastAPI endpoint handlers directly invoke low-level PDF manipulation methods. All PDF operations are mediated through abstract interfaces:
- Mobile: `mobile/lib/services/pdf/pdf_engine.dart`
- Backend: `backend/app/engines/interfaces/engine.py`

This isolation ensures that future engine upgrades, security patches, or platform-specific optimizations do not cause architectural regressions.
