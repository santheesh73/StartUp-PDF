# Phase 15 progress

Brief: [MASTER-PROMPT.md](MASTER-PROMPT.md). Decisions: [DECISIONS.md](DECISIONS.md).

## Status

| Phase | State |
| --- | --- |
| 0 Environment | Done |
| 1 Stop the harm | Done |
| 2 PDF engine | Done: 23 tools pass on the server (`scripts/real_file_matrix.py`: 414 combinations, 0 unexpected) |
| 3 Jobs and safety | Done: `backend/tests/test_job_safety.py` |
| 4 Contracts and website | Done: 23 tools pass in the browser (`website/e2e`). Docker images are written but not built, because there is no Docker daemon here |
| 5 Unfinished tools | In progress |
| 6 Mobile | Not started |
| 7 Automation and final check | Not started |

## Environment (Linux cloud container, 24 December 2026)

| Tool | State |
| --- | --- |
| Python 3.13 and 3.11 with `pikepdf` 10.19.0, `pypdfium2` 5.16.0 | Works, opens PDFs |
| Node 22.24.0 | Available |
| Flutter 3.50.4 | Available |
| LibreOffice 24.2 | Available |
| Tesseract 5.3.4 with `eng` and `tam` | Installed |
| Chromium (Playwright) | Available |
| veraPDF 1.30.4 | Downloaded from Maven Central, checksum verified (SHA-1 `4ebe57bb…`) |
| qpdf 11.9.0, Poppler | Available |
| Docker | Client only, no daemon: images cannot be built here |
| Android SDK | Missing: `dl.google.com` is not allowed by this environment's network |
| iOS / Xcode | Needs a Mac |

## Baseline at `05025d6`

| Check | Result |
| --- | --- |
| Backend tests | 150 passed |
| Backend Ruff and Mypy | Clean |
| Website tests | 109 passed |
| Website typecheck and lint | Clean |
| Website production dependencies | 1 critical and 2 high advisories |
| Mobile tests and analysis | **The app does not compile.** `lib/services/pdf/optimization/` imports files that do not exist. |

## Resume

```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.lock -e ".[dev]"
```

```bash
VERAPDF_PATH=/path/to/verapdf.jar python -m pytest -n 4
```

```bash
VERAPDF_PATH=/path/to/verapdf.jar python ../scripts/real_file_matrix.py --images /tmp/matrix
```

Browser tests (production build, real API and worker):

```bash
cd website && NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1 npm run build && PYTHON=/path/to/venv/bin/python VERAPDF_PATH=/path/to/verapdf.jar npm run test:e2e -- --trace off
```

## Found by the browser tests

- PDF to PDF/A always failed through `/jobs`: the worker writes to a `.out` file, and veraPDF skips files without a `.pdf` extension. Fixed, with `test_pdfa_result_without_pdf_extension`.
