# Comprehensive Engineering Test Strategy

**Document ID:** ENG-TST-001  
**Project:** Startup-PDF  
**Phase:** 1 of 14  
**Author:** QA Architect & DevSecOps Lead

---

## 1. Testing Pyramid & Verification Tiers

Startup-PDF enforces a multi-tier testing strategy across all three independent software applications and shared contracts:

```text
               ▲
              / \
             /E2E\             Browser Smoke Tests & Device Integration
            /-----\
           / Engine\           Real-Engine PDF Generation & Conformance Tests
          /---------\
         / Component \         Flutter Widget Tests & Next.js React Tests
        /-------------\
       /  Unit & Spec  \       Domain Models, Zod / Pydantic Schemas, Functional Results
      /─────────────────\
```

---

## 2. Platform-Specific Testing Suites

### 2.1 Contracts & Specifications
- **Tool Catalog Validation:** Asserts that `contracts/tool-catalog.json` contains exactly 33 unique tool IDs conforming to `schemas/tool-item.json`.
- **OpenAPI Schema Validation:** Verifies syntax and schema consistency between `contracts/openapi.yaml`, Next.js Zod schemas, and FastAPI Pydantic models.

### 2.2 Mobile Application (Flutter)
- **Unit Tests (`mobile/test/core/`, `mobile/test/domain/`):** Tests functional `Result<T, E>` types, error hierarchies, logger redaction, and `PdfTool` domain models.
- **Widget Tests (`mobile/test/widget_test.dart`):** Verifies rendering of `HomeScreen`, navigation to `ToolCatalogScreen`, theme toggling, and dialog interactions.
- **Integration Tests (`mobile/integration_test/`):** Verifies platform channel FFI communication with PDFium and file picker interaction on emulators/simulators.

### 2.3 Website & Workspace (Next.js)
- **Schema & Component Tests (`website/tests/`):** Validates Zod request/response parsing, boundary errors, negative numbers, missing files, and UUID formats.
- **UI Tests:** Verifies responsive rendering of landing page, accessible aria-labels on buttons and file inputs, and interactive state transitions in the workspace.

### 2.4 Backend Processing Service (FastAPI)
- **Endpoint Tests (`backend/tests/test_health.py`):** Verifies health endpoint honesty (engines correctly reported as `under_evaluation` or `not_configured`).
- **Job Lifecycle Tests (`backend/tests/test_jobs.py`):** Tests job creation (`202 Accepted`), schema validation failure (`422`), job status queries, cancellation (`200`), and 404 handling.

---

## 3. Negative Testing & Critical Edge Cases

Every tool implementation in subsequent phases must execute tests covering these mandatory edge cases:

| Edge Case Category | Specific Scenario | Expected Behavior |
| :--- | :--- | :--- |
| **Empty Inputs** | 0 files submitted or 0 byte file | Reject with `422` / `EMPTY_INPUT_ERROR` before engine invocation |
| **Malformed Magic Bytes** | Text file renamed to `.pdf` | Fail magic byte check (`%PDF-`); return `PDF_CORRUPTED` |
| **Password Protected** | Encrypted PDF submitted without passphrase | Prompt user for passphrase; fail with `PDF_PASSWORD_REQUIRED` |
| **Page Range Overflow** | User requests page 15 of a 5-page PDF | Validation error; refuse execution with `INVALID_PAGE_RANGE` |
| **Memory Spike** | File with 1,000+ pages or 50MB+ scanned images | Stream pages in batches; prevent OOM termination |
| **ZipSlip Vulnerability** | Split output file contains `../../etc/passwd` | Sanitize relative paths; extract strictly within target directory |
