# Phase 15 progress

Brief: [MASTER-PROMPT.md](MASTER-PROMPT.md). Decisions: [DECISIONS.md](DECISIONS.md).

## Status

| Phase | State |
| --- | --- |
| 0 Environment | Done |
| 1 Stop the harm | Done |
| 2 PDF engine | In progress |
| 3 Jobs and safety | Not started |
| 4 Contracts and website | Not started |
| 5 Unfinished tools | Not started |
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
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
```

```bash
python -m pytest
```
