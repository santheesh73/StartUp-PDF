# Backend Verification & Automated Testing Suite
## Test Architecture, Fixture Mechanics, Static Analysis, and CI Automation

**Document ID:** ENG-TST-006  
**Project:** Startup-PDF  
**Phase:** 6 of 14 — Secure Online Processing Backend & API Integration  
**Date:** 2026-10-22  
**Author:** QA Automation Lead, Senior Backend Engineer  
**Status:** IMPLEMENTED AND VERIFIED  

---

## 1. Test Architecture & Pytest Configuration

The backend test suite (`backend/tests/`) is structured to validate all layers independently and in end-to-end concert:

```
backend/tests/
├── conftest.py                   # Shared FastAPI TestClient fixture
├── fixtures/
│   └── sample_pdfs.py           # Programmatic ISO 32000-1 test fixture generator
├── test_health.py               # Health check and engine status tests
├── test_tools.py                # Tool catalog discovery tests
├── test_contracts_and_catalog.py# Contract alignment and enum integrity tests
├── test_job_state.py            # Unit tests for job state machine transitions
├── test_storage.py              # Unit tests for LocalStorage, sanitization, TTL purge
├── test_standard_engine.py      # Unit tests for StandardPdfEngine and invariant checks
├── test_upload_endpoint.py      # API tests for /files/upload (valid, empty, corrupt, size)
├── test_jobs_lifecycle.py       # API tests for job submission, idempotency, download errors
└── test_end_to_end_rotation.py  # Full end-to-end integration slice (upload -> rotate -> download -> verify)
```

---

## 2. Test Execution Commands & Verification

### 2.1 Backend Automated Verification (Python 3.11+)
From the `backend/` directory:

```bash
# 1. Run full pytest test suite
pytest

# 2. Run Ruff linter (code formatting, imports, style compliance)
ruff check .

# 3. Run Mypy strict typechecker
mypy app
```

### 2.2 Shared Contract Verification
From the repository root:

```bash
python contracts/validate_catalog.py
```

### 2.3 Website Client Verification
From the `website/` directory:

```bash
npm run typecheck
npm test
```

---

## 3. Real Transformation & Invariant Validation

Startup-PDF forbids mock-only verification for PDF transformations.
The integration test `backend/tests/test_end_to_end_rotation.py`:
1. Generates a fresh, 3-page ISO 32000-1 PDF document with verified rotations `[0, 0, 0]`.
2. Posts the multipart file to `/api/v1/files/upload`, receiving an authorized `fileId`.
3. Submits a `rotate-pdf` job targeting page 2 with an angle of 90 degrees.
4. Waits for asynchronous worker execution until the job reaches `succeeded`.
5. Streams the output artifact via `/api/v1/jobs/{job_id}/download`.
6. Re-opens and lexes the downloaded bytes using `StandardPdfEngine.inspect_pdf`.
7. Asserts mathematical and structural invariants:
   - Output page count strictly equals 3.
   - Page 1 rotation is 0 degrees.
   - Page 2 rotation is 90 degrees.
   - Page 3 rotation is 0 degrees.
   - The original uploaded document bytes are verified unaltered, proving strict read-only non-destructive invariance.
