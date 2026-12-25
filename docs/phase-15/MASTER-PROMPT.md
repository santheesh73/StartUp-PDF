# MASTER PROMPT: Startup-PDF repair, completion and Phase 15

You are the senior engineer responsible for Startup-PDF: a Flutter mobile app, a Next.js website and a FastAPI backend that share one catalog of 33 PDF tools.

Repository: `https://github.com/santheesh73/StartUp-PDF`
Start from: branch `fix/pre-phase-15-complete-remediation`, commit `05025d6`

An independent audit on 24 December 2026 ran the code on real PDFs. The surrounding architecture is sound, but the PDF engine returns wrong, broken or fake output for most tools marked "available". Your job is to repair what exists, finish the missing work and prove each result on real files.

Work through the phases in order. Do not start a phase until the previous phase's gate passes. If your session ends early, `docs/phase-15/PROGRESS.md` must let the next session continue without repeating work.

---

## 1. Rules that override everything else

1. **Never fake success.** If a tool did not do its job, the job must fail with a clear error code. Returning the input unchanged, a blank page or a placeholder is a failure.
2. **"Available" means proven.** A tool is `available` only when it passes the real-file tests in section 4. Code existing, a page existing or a unit test passing is not proof.
3. **Do not trust earlier reports.** Files in `docs/` contain claims the audit disproved. Trust only code you have run.
4. **Do not parse PDFs with regular expressions in the backend.** That is the root cause of most failures.
5. **Never weaken, skip or delete a test to make it pass.** Some existing tests assert false things (section 3, item 1). Correct those and say so in the final report.
6. **Licences.** Do not add AGPL or GPL code. PyMuPDF, MuPDF and Ghostscript are banned, and so is anything that depends on them, including `pdf2docx`.
7. **Privacy.** Never upload a document silently. Never log document text, passwords, keys, tokens or filenames. Never modify the user's original file.
8. **Git.** Create the branch `feat/phase-15-rebuild` from `05025d6`. Make small commits. Do not force-push, rewrite history, merge any pull request or push to `main`.
9. **Scope.** Keep exactly 33 tools in 8 categories, the three-app structure and the current visual design. Do not add features that are not listed here.
10. **Do not deploy anything.** Make the project deployment-ready and stop there.
11. **Report blockers honestly.** State the command you ran and the exact error. Never describe something as built or tested when it was not.

When a detail is not specified, choose the simplest safe option, record it in `docs/phase-15/DECISIONS.md` and continue. Stop and ask only if a choice would destroy data, cost money or break one of these rules.

---

## 2. Phase 0: check the environment

The project has been developed on Windows, where App Control has already blocked one native Python library. The new engine uses native libraries, so check this first.

1. Create a Python 3.11+ virtual environment and run:
   `python -c "import pikepdf, pypdfium2; print(pikepdf.__version__)"`
2. If Windows blocks it, use WSL2 or a Linux dev container for all backend work. **Do not return to the regex engine as a workaround.**
3. Record whether each of these is available: Node 20.9 or newer, Docker, Flutter, Android SDK, LibreOffice (`soffice`), Tesseract with `eng` and `tam`, Chromium (through Playwright), veraPDF, qpdf, Poppler.
4. Install the free tools you can. Record the rest as blockers.
5. Run every existing check and save the results as the baseline. The audit measured 150 backend tests and 109 website tests passing.

**Gate 0:** `pikepdf` and `pypdfium2` import and open a PDF. The baseline is written to `PROGRESS.md`.

---

## 3. Phase 1: stop the harm

These changes come first because users could be hurt by the current behaviour.

1. **Remove the false "available" rule.** A fixed list of 23 tools is forced to be `available` in four places. Changing the catalog alone will break these checks:
   - `scripts/validate_catalog.py` (`verified_tools`)
   - `backend/tests/test_contracts_and_catalog.py`
   - `website/tests/contracts.test.ts` (`implementedToolIds`)
   - `mobile/test/domain/tool_test.dart` (`implementedToolIds`)

   Delete all four lists. Create one evidence file, `contracts/verified-tools.json`, that maps each tool and platform to the real-file tests proving it. The rule becomes: a tool may be `available` only if it has evidence there, and every listed test must exist and pass.
2. **Record status per platform.** Add a `platformStatus` object (`server`, `website`, `mobile`) to each catalog tool. Keep the existing `status` field, and set it to `available` only when at least one platform is proven. Each app must show the status of its own platform.
3. **Mark every tool `in_development`** except Edit PDF, Organize Pages and PDF Forms on the server and website. Return each tool to `available` only when it passes its gate. Keep the nine planned tools as `planned` until you build them. No mobile tool is available until Phase 6.
4. **Remove duplicate tool lists.** `backend/app/api/v1/endpoints/tools.py` holds an outdated `DEFAULT_TOOLS` copy. The Docker image does not contain `contracts/`, so production would show that old list. Delete the copy, ship the real catalog inside the image and fail at startup if it is missing. Do the same for `ONLINE_VERIFIED_TOOLS` and `MOBILE_OFFLINE_TOOLS` in `website/lib/catalog.ts`.
5. **Reject unsupported tools immediately.** `create_job` currently saves them as `queued` forever. Return HTTP 422 with `TOOL_NOT_AVAILABLE` and create no job.
6. **Correct the privacy page** so it describes only what the code does today. Update it again after Phase 3.

**Gate 1:** all suites pass with the corrected rules. No tool without evidence is shown as available anywhere.

---

## 4. Phase 2: replace the backend PDF engine

`docs/engineering/pdf-engine-decision.md` already approved `pikepdf` for the backend, but the code never used it. Follow that decision.

### 4.1 Libraries

| Purpose | Library | Licence |
| --- | --- | --- |
| Structure, pages, encryption, repair, compression | `pikepdf` | MPL-2.0 |
| Rendering, text search, text positions | `pypdfium2` | BSD-3 / Apache-2.0 |
| Digital signatures | `pyhanko` | MIT |
| Drawing overlays and reports | `reportlab` | BSD |
| Tables and text layout extraction | `pdfplumber` | MIT |
| Images | `pillow` | MIT-CMU |
| OCR | Tesseract command line | Apache-2.0 |

Confirm each licence when you install it. Pin exact versions in a lock file, and use a Pillow version without the open advisory `CVE-2026-137940`.

### 4.2 Structure

Replace the 1,000-line `standard_engine.py` with one small module per tool behind the existing `BackendPdfEngine` interface. Every tool uses one shared `open_document()` function that:

- opens the file with `pikepdf`, including object streams, cross-reference streams and encrypted files
- returns `PASSWORD_REQUIRED` or `WRONG_PASSWORD` for encrypted files instead of processing them
- returns `INVALID_PDF` for unreadable files
- enforces `MAX_PAGES_PER_JOB` for **every** tool (today only some tools check it)

Delete the regex parsing in `pdf_utils.py`, `redaction.py`, `crypto.py`, `repair.py`, `ocr.py`, `comparison.py`, `inspection.py`, `signatures.py`, `optimization/`, `intelligence/`, `editing/` and `forms/` as each part is replaced. Edit and Forms already work on ordinary files, so keep their request format and behaviour.

### 4.3 Traps found while testing the new libraries

- **Deleted pages can survive.** With plain `del pdf.pages[i]`, a bookmark, link or accessibility tag that points to the page keeps its full content in the saved file. Before deleting a page, empty its dictionary (`/Contents`, `/Resources`, `/Annots` and everything else). Then remove the bookmarks, links, named destinations and structure tags that point to it. Emptying the page first removed the leak in testing. Use one shared `purge_pages()` helper for Remove, Extract, Split and Redact.
- **Overlay sources must stay open.** `page.add_overlay(pikepdf.open(buf).pages[0])` fails because the temporary PDF is freed. Keep a reference to it until `save()` finishes.
- **Page settings can be inherited.** Read page size, rotation and resources through `pikepdf`'s page properties, not from the raw page dictionary.
- **Indian-language text needs shaping.** Watermarks, page numbers, added text and translated output must render Tamil correctly. Bundle an open-licence font such as Noto Sans Tamil and enable text shaping. Check the rendered image by eye.

### 4.4 Real test files

Create `backend/tests/fixtures/real/` with a generator script, and commit the PDFs. Do not reuse the tiny hand-written PDFs as proof. Include at least:

| File | Why it matters |
| --- | --- |
| ReportLab PDF, 3 pages, built-in font, one image | Compressed text streams |
| ReportLab PDF with an embedded TrueType font | Text is stored as glyph codes |
| LibreOffice-exported PDF | Accessibility tags, indirect stream lengths |
| Inherited page size and rotation | Broke Rotate, Crop and Merge |
| Image-only scan containing readable words | OCR and PDF to JPG |
| Object streams (PDF 1.5+) | Rejected or damaged by the old engine |
| AES-256 and AES-128 encrypted files | Unlock failed on both |
| Bookmarks and links between pages | Deleted-page leak |
| Tamil text, and a Tamil filename | Fonts and downloads |
| Form with text, checkbox and dropdown fields | Forms |
| Truncated file and one with a damaged cross-reference table | Repair |
| Crafted file: `%PDF-1.7`, then `1 0 obj ` repeated 40,000 times, then `%%EOF` | Froze the old server for over 60 seconds |
| Small file that decompresses to over 500 MB | Memory limit |

Put a unique marker on every page (for example `PAGE2-MARKER`) and a unique secret string on some pages, so leaks can be detected.

### 4.5 Checks for every tool

Write one shared `assert_valid_output()` helper and use it for every PDF result:

1. `pikepdf` opens the file and `check_pdf_syntax()` reports no problems.
2. `pypdfium2` renders every page without an error.
3. The page count is correct.
4. Text that should remain is still extractable with a second library.
5. The rendered pages match the expected result. Compare images, not just bytes.

Run every tool against every suitable file in 4.4. Each combination must produce a correct result or a specific, documented error.

### 4.6 What each tool must do

| Tool | Current fault | Must pass |
| --- | --- | --- |
| Merge | Loses inherited page size | Size, rotation, fonts, form fields and bookmarks kept; file order kept |
| Split, Extract, Remove | Deleted pages remain in the file | Marker absent from **every decompressed object** in the output. Split returns all requested ranges; use a ZIP when there is more than one |
| Organize | Fails on object streams | Correct order on all files |
| Rotate | Resets inherited rotation on other pages | Chosen pages gain the angle; others unchanged |
| Crop | Assumes US Letter when size is inherited | Correct box on all files, including rotated pages |
| Page Numbers, Watermark | Nothing visible | Visible in the rendered image, correct position on rotated pages, original content intact |
| Compress | Not reachable through `/jobs` | Works through `/jobs`. If the result is not smaller, return the original and say so |
| Repair | Never tested on damaged files | Recovers both damaged files, or fails clearly |
| Protect | Damages files; uses RC4 | AES-256 (`R=6`). Opens with the correct password, fails with a wrong one, title and metadata unreadable without it. Chosen permissions apply |
| Unlock | Rejects correct AES-256 password | Works for RC4, AES-128 and AES-256. Wrong password returns `WRONG_PASSWORD` |
| Redact | Leaks text | See 4.7 |
| Sign | Digital signature not detected | Use `pyhanko`. A separate validator reports one intact signature. Changing one byte makes it invalid. Label self-signed certificates "identity not verified" |
| Compare | Report cannot be opened | Valid report showing text and visual differences for each page |
| PDF to JPG | Draws text on a white page | True rendering with `pypdfium2`. All selected pages; ZIP when more than one |
| JPG to PDF, Scan to PDF | PNG files come out blank; phone photos sideways | Decode with Pillow, apply `ImageOps.exif_transpose`, flatten transparency onto white. Output matches source for JPG, PNG (RGB, RGBA, grey, palette), WebP and BMP |
| OCR | Returns the input unchanged | Render at 300 DPI, run Tesseract with `textonly_pdf=1`, overlay the invisible text. Known words become extractable and the page looks identical. If Tesseract is missing, fail with `OCR_ENGINE_UNAVAILABLE`. Delete the client-supplied `recognizedTexts` shortcut |
| PDF/A | Damages most files | Available only if veraPDF passes every output. Without veraPDF, keep `in_development` |
| Edit, Forms | Fail on object streams | Keep current behaviour; pass on all files, plus checkbox and dropdown fields |

### 4.7 Redaction

This tool can cause real harm, so use the safest method:

1. Find the text with `pypdfium2`'s text search and get its rectangles. Also accept user-drawn regions, with an explicit page number for each.
2. Render each affected page to an image at 200 DPI or higher, paint the boxes **into the pixels** and replace the whole page with that image. The page keeps no hidden text. Leave other pages untouched.
3. Run `purge_pages()` on each original page.
4. Remove matching text from metadata, XMP, bookmarks, annotations, form values, accessibility tags and attachment names. If the document has attachments, remove them and tell the user.
5. Verify the saved file with two separate text extractors, and search every decompressed object. If the text is still found, delete the output and fail with `REDACTION_VERIFICATION_FAILED`.
6. If a search term matched nothing, fail with `NO_MATCHES_FOUND`. Never return success with zero redactions.
7. For scanned pages with no text layer, tell the user that text search cannot see the image and offer region redaction or OCR first.
8. Tell the user that redacted pages become images and their text can no longer be selected.

**Gate 2:** all tools in 4.6 pass on all suitable files. A script, `scripts/real_file_matrix.py`, prints the full result table and saves before/after images. Look at the images yourself before marking anything available.

---

## 5. Phase 3: jobs, data and server safety

1. **One executor.** The API must only save jobs. Remove `asyncio.create_task` and the in-memory job caches from `JobService`. Only `app.worker` claims and runs jobs. The audit saw 9 of 16 jobs picked up by both processes.
2. **Shared file lookup.** `LocalStorage` loads its file list once at startup, so the worker cannot see newer uploads. Read metadata from the database or disk on every lookup.
3. **Isolated processing.** Run each job in a separate spawned process, with a hard time limit that kills it and a memory limit (`RLIMIT_AS` on Linux). Apply the same runner to the direct `/documents/*`, `/signatures/*` and `/optimization/*` endpoints. No PDF work may run inside the API's event loop.
4. **Cancellation and recovery.** Cancelling must stop the running process and delete its files. Final states must never be overwritten. A job whose worker died is retried up to its limit, then marked failed.
5. **Passwords and keys.** They are currently stored in plain text in `jobs.parameters_json`. Encrypt secret parameters with AES-GCM, using a key derived from a dedicated `JOB_SECRETS_KEY`, and store them in a separate table. Delete them as soon as the job reaches a final state or expires. Never return or log them. Write a migration that removes secrets already stored.
6. **Cleanup.** Expired files are deleted only at startup today. Run cleanup in the worker every five minutes for files, jobs, secrets, sessions, ownership rows and rate-limit rows.
7. **Uploads.** Rate-limit them (150 of 150 rapid uploads were accepted). Stream to disk and stop as soon as the size limit is passed, instead of reading the whole body into memory. Limit total storage per user.
8. **Image limits.** Set Pillow's pixel limit and reject oversized images.
9. **Idempotency.** Scope keys to the user and store a hash of the request. The same key with a different request returns 409. Add a unique database constraint. Two anonymous callers must never share a job.
10. **Filenames.** Tamil filenames return HTTP 500 on download, and a quote in a name can inject header fields. Build `Content-Disposition` with a safe ASCII name plus RFC 5987 `filename*=UTF-8''...`, in one shared function.
11. **Client address.** Support trusted proxy settings, so rate limits do not treat all users behind a proxy as one person.
12. **AI errors.** Convert provider timeouts and HTTP errors into clear 502, 503 or 504 responses instead of 500.

**Gate 3:** tests prove each item, including:

- the crafted freeze file and the decompression file fail cleanly while `/health/live` keeps answering in under one second
- 20 simultaneous jobs each run exactly once
- a killed worker's job is recovered by a worker that was started before the upload
- a test password appears nowhere in the database, logs or storage after the job ends
- an expired file is gone without a restart

Then update the privacy page to match exactly.

---

## 6. Phase 4: contracts, configuration and website

1. **OpenAPI.** Some paths, such as `/api/v1/auth/login`, sit under a server URL that already ends in `/api/v1`, so the documented address is doubled. Fix them all. Add a test that compares `contracts/openapi.yaml` with FastAPI's generated schema and fails on any difference.
2. **Backend packaging.** `httpx` is imported at runtime but listed only as a dev dependency, so production crashes. Move it. Set package discovery to `app*` only, because the generated `storage/` folder breaks `pip install -e .`.
3. **Production settings.** In production, refuse to start unless `AUTH_SECRET_KEY` and `JOB_SECRETS_KEY` are strong and `AUTH_REQUIRED` is true. Add every required variable to `docker-compose.prod.yml` as `${NAME:?message}`, with no real values.
4. **Images.** Use a slim image for the API, and a worker image containing LibreOffice, Tesseract (`eng`, `tam`), Chromium and fonts. Run both as a non-root user. Use a supported Node version for the website. Add `.dockerignore` files. Build and start the stack locally if Docker is available. Otherwise report it as unverified.
5. **Upgrade the website** to the current patched Next.js 16 release with its matching React version, and update Zod, PostCSS, Vitest and ESLint. Expect these changes: route `params` are asynchronous, `next lint` no longer exists (use the ESLint command line with a flat config) and Zod 4 has breaking changes. The production audit must show no critical or high findings.
6. **Sign-in.** Add sign-up, sign-in and sign-out pages using the current design. Keep the access token in memory. Move the refresh token to an `HttpOnly`, `Secure`, `SameSite` cookie, with an origin check on the refresh endpoint. Refresh once on a 401, then send the user to sign in.
7. **Tool pages.** Every tool uses the same flow: choose file, set options, review, process, download. Show real progress, clear errors for each code and any limitation before processing.
8. **Leftovers.** Replace the disabled contact form with a working `mailto:` link or remove the page. Remove "Phase 1" wording. Fix the 17 `file:///d:/Projects` links. Add a content security policy.
9. **Browser tests.** Use Playwright to run sign-in, upload, process and download for Merge, Redact, Protect and OCR against the real backend.

**Gate 4:** all website checks, the browser tests and the contract comparison pass.

---

## 7. Phase 5: finish the ten unfinished tools

Build these on the new engine only. Describe approximate conversions honestly in the interface.

| Tool | Method | Must pass |
| --- | --- | --- |
| Word, PowerPoint, Excel to PDF | LibreOffice headless, with a new profile per job, macros disabled, no network and a time limit | Text, tables, images and page count correct on real documents, including Tamil |
| HTML to PDF | Playwright Chromium. JavaScript off. Block every network and `file:` request; allow only `data:` | Matches the page. A test proves it cannot reach internal addresses or local files |
| PDF to Word | `pdfplumber` and `python-docx`. Label "approximate layout" | Text, headings, simple tables and images present; opens in LibreOffice. A normal text PDF must not be called "scanned" |
| PDF to Excel | `pdfplumber` and `openpyxl` | Real table cells. If there are none, fail with `NO_TABLES_FOUND` |
| PDF to PowerPoint | `python-pptx`, one slide per page as an image, with extracted text in the notes. Label "slides are images" | Slide count and appearance match |
| PDF to Markdown | `pdfplumber` | Headings, lists and tables on real files |
| AI Summarizer | Existing provider interface | Needs consent every time. Split long documents and combine the results instead of cutting at 50,000 characters |
| Translate PDF | Same, with a downloadable result | Tamil renders correctly. States that the layout is not kept |

For AI tools, use a fake HTTP provider in tests. Without a real key, return 503 and leave the tool `in_development`. Treat document text as untrusted data: instructions inside a PDF must not change the task.

If a dependency cannot be installed here, finish the code, leave the tool `in_development` and record the blocker.

**Gate 5:** every tool marked available passes with real documents, and you have looked at the rendered results.

---

## 8. Phase 6: make the mobile app real

The app has no file picker, so users can only open built-in samples. There are no Android or iOS projects.

1. Run `flutter create --platforms=android,ios .` inside `mobile/` and keep the existing `lib/`, `test/` and `pubspec.yaml`. Choose a permanent application ID and record it.
2. Add maintained packages with permissive licences for picking files, choosing images, taking photos, app storage, and saving and sharing. Request only the permissions needed. Support "Open with" and "Share to" for PDF files.
3. Replace "Load Sample PDF" with the real picker on **every** tool screen and in the viewer. Keep samples only in debug builds.
4. Add a PDFium-based package with a permissive licence. Use it for page viewing, thumbnails and PDF to JPG. The current PDF to JPG is not true rendering.
5. The Dart parser cannot read object streams, cross-reference streams or encrypted files. Add support, or use the PDFium package if it can perform the operation. If a file is unsupported, say so clearly and never save a damaged result.
6. Run the files in 4.4 through every mobile tool, with the same checks for hidden pages, visible watermarks and image orientation. Save results with a new name and never overwrite the original.
7. Run long work off the UI thread, with progress and cancel.
8. Local tools must work in airplane mode. Do not add silent uploads. Tools that work only online must say so.
9. Set the app name, icon, splash screen, version and release signing configuration. Keep keystores out of Git.
10. Build a release APK and AAB. Test on an emulator or phone: pick a real PDF, process it, save it, reopen it and share it. Build iOS only on a Mac, or report it as blocked.

If Flutter cannot be installed, complete the Dart changes, mark every mobile tool unverified and say so at the top of the final report.

**Gate 6:** `flutter analyze` and `flutter test` pass, and the APK opens and processes a PDF chosen by the user.

---

## 9. Phase 7: automation and final check

1. **CI:** run contracts, backend, real-file matrix, website, browser tests, dependency audit, licence check, secret scan, Docker build and Android build. Install Tesseract and LibreOffice in the backend job. GitHub billing currently blocks CI, so also provide one local command that runs the same checks.
2. **Logs and metrics:** job counts, duration, failure rate, queue length, storage use and worker heartbeat. Include no document text, filenames or personal data. `/health/ready` must fail when the database, storage or worker is down.
3. **Documentation:** rewrite `README.md`, `docs/known-limitations.md` and `docs/deployment.md` to match the real system. Move old phase reports to `docs/archive/`, with a note that they contain superseded claims.
4. **Full re-run:** start from a fresh clone and run everything again.
5. **Adversarial review:** act as an outside auditor and try to break your own work. Attempt to recover redacted text and deleted pages, read another user's file, freeze the server, and find a tool that claims success without doing its job. Fix what you find and add a test for each.

---

## 10. Working method

- Keep `docs/phase-15/PROGRESS.md` current: phase, finished items, next step, commands to resume and open blockers.
- Write the failing real-file test first, then the fix.
- After each tool, run its tests and commit.
- If the same fix fails three times, stop, write down what you learned and try a different approach.
- Do not write long reports during the work.

## 11. Final report

Create one file, `docs/phase-15/FINAL-REPORT.md`, containing:

1. A status line, one of `COMPLETE`, `COMPLETE WITH DOCUMENTED LIMITATIONS` or `INCOMPLETE`.
2. A table of all 33 tools with their status on server, website and mobile, and the test that proves each one.
3. Each problem in this prompt: fixed or not fixed, with the commit and the test.
4. The exact commands you ran and their results.
5. Everything not built, not run or not verified, and why.
6. Tests you corrected, and why they were wrong.
7. Actions only the owner can take.

Use `COMPLETE` only if every gate passed and nothing is unverified. An honest `INCOMPLETE` is better than a false `COMPLETE`.

**Begin with Phase 0 now.**
