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
| 5 Unfinished tools | Done: 8 converters proven on server and website, so 31 of 33 tools. AI Summarizer and Translate PDF work, but stay `in_development` because a deployment has no key. The matrix covers 27 tools: 486 combinations, 0 unexpected |
| 6 Mobile | Done on Android: 18 tools, release APK and AAB built, and the APK tried on an emulator. iOS needs a Mac |
| 7 Automation and final check | Done, see [FINAL-REPORT.md](FINAL-REPORT.md). GitHub does not start CI because of its billing |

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
| Android SDK 36, NDK 28.2 | Installed from `dl.google.com`. The emulator works without hardware acceleration (`ANDROID_I_WANT_MY_TCG=yes`), starts in 4 minutes |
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

## Next step

Nothing is left that can be done in this environment. The open points need the owner, a Mac, Docker or a
key: see "Actions for the owner" in the [final report](FINAL-REPORT.md).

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

Everything, with one command (needs `ANDROID_HOME` for the Android part):

```bash
VERAPDF_PATH=/path/to/verapdf.jar python scripts/check.py
```

If Maven Central answers 429 (Too Many Requests) during an Android build, wait and start it again.

Browser tests (production build, real API and worker):

```bash
cd website && NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1 npm run build && PYTHON=/path/to/venv/bin/python VERAPDF_PATH=/path/to/verapdf.jar npm run test:e2e -- --trace off
```

## Found by the browser tests

- PDF to PDF/A always failed through `/jobs`: the worker writes to a `.out` file, and veraPDF skips files without a `.pdf` extension. Fixed, with `test_pdfa_result_without_pdf_extension`.

## Found in Phase 5

- ReportLab's own text shaping draws vowel signs such as the one in கை on the wrong side. This affected every text we add (watermark, edit, forms, translation), although Phase 2 called it correct. Fixed, with `test_text_drawing.py`, which compares nine scripts with a browser.
- A chart on top of a table hid the table from PDF to Excel. Fixed. The lines of the chart still add empty rows and columns.
- Text that Excel cuts off at a filled neighbour cell is also cut off in the PDF.
- PDFium reads some Tamil text from browser-made PDFs in a slightly wrong order. This affects the notes of PDF to PowerPoint and the text sent to the AI provider.
- The AI tools were run once against a real provider with our own test text: the summary was right, an instruction inside the document was not followed, and the Tamil PDF looked right.

## Found on the Android emulator

- "Open with" and "Share to" showed "Page Not Found": Flutter took the address of the file for a page of the app. Fixed, with `platform_test.dart`.
