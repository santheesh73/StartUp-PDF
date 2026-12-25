# Final report

**Status: `INCOMPLETE`**

Of 33 tools, 31 work on the server and the website, and 18 in the mobile app. The report says
`INCOMPLETE` because the iOS app was never built, and the two AI tools have no key for a provider.

Date: 25 December 2026. Branch `feat/phase-15-rebuild`, from `05025d6`.

| Gate | Result |
| --- | --- |
| 0 Environment | Passed |
| 1 Stop the harm | Passed |
| 2 PDF engine | Passed: 27 tools on all test files, 486 combinations, 0 unexpected |
| 3 Jobs and safety | Passed |
| 4 Website | Passed. GitHub builds the images and starts the whole system |
| 5 Unfinished tools | Passed for 8 tools. AI Summarizer and Translate PDF stay `in_development` |
| 6 Mobile | Passed on Android with an emulator. iOS was not built |
| 7 Automation | Passed. All five GitHub checks pass on `main` (`55bbb4e`) |

## 1. Tools

"Yes" means proven with real files. The table names one test per platform. `contracts/verified-tools.json`
has all of them. On the website, `website/e2e/tools.spec.ts` runs every available tool in a browser
against the real API and worker.

| Tool | Server | Website | Mobile | Test |
| --- | --- | --- | --- | --- |
| Merge PDF | Yes | Yes | Yes | `real/test_page_tools.py::test_merge_real_files` · `engine/page_tools_test.dart::keeps the size, rotation and look of all files in order` |
| Split PDF | Yes | Yes | Yes | `real/test_page_tools.py::test_deleted_pages_leave_no_trace_real_files` · `engine/page_tools_test.dart::split-pdf, extract-pages, remove-pages leave nothing behind` |
| Remove Pages | Yes | Yes | Yes | `real/test_page_tools.py::test_deleted_pages_leave_no_trace_real_files` · `engine/page_tools_test.dart::split-pdf, extract-pages, remove-pages leave nothing behind` |
| Extract Pages | Yes | Yes | Yes | `real/test_page_tools.py::test_deleted_pages_leave_no_trace_real_files` · `engine/page_tools_test.dart::split-pdf, extract-pages, remove-pages leave nothing behind` |
| Organize/Reorder Pages | Yes | Yes | Yes | `real/test_page_tools.py::test_organize_real_files` · `engine/page_tools_test.dart::organize-pages and rotate-pdf` |
| Compress PDF | Yes | Yes | Yes | `real/test_document_tools.py::test_compress_real_files` · `engine/image_tools_test.dart::compress-pdf never makes a file larger` |
| Repair PDF | Yes | Yes | No, website only | `real/test_security_tools.py::test_repair_damaged_real_files` |
| JPG to PDF | Yes | Yes | Yes | `real/test_document_tools.py::test_images_to_pdf_match_the_source_real_files` · `engine/image_tools_test.dart::jpg-to-pdf shows every kind of picture` |
| Word to PDF | Yes | Yes | No, website only | `real/test_office_tools.py::test_tamil_office_documents` |
| PowerPoint to PDF | Yes | Yes | No, website only | `real/test_office_tools.py::test_tamil_office_documents` |
| Excel to PDF | Yes | Yes | No, website only | `real/test_office_tools.py::test_tamil_office_documents` |
| HTML to PDF | Yes | Yes | No, website only | `real/test_html.py::test_a_page_is_printed_as_it_looks` |
| PDF to JPG | Yes | Yes | Yes | `real/test_document_tools.py::test_pdf_to_jpg_real_files` · `engine/image_tools_test.dart::pdf-to-jpg shows the real page` |
| PDF to Word | Yes | Yes | No, website only | `real/test_office_tools.py::test_text_of_real_files_is_kept` |
| PDF to PowerPoint | Yes | Yes | No, website only | `real/test_office_tools.py::test_pdf_to_powerpoint_looks_like_the_pdf` |
| PDF to Excel | Yes | Yes | No, website only | `real/test_office_tools.py::test_excel_there_and_back` |
| PDF to Markdown | Yes | Yes | No, website only | `real/test_office_tools.py::test_pdf_to_markdown_headings_lists_and_tables` |
| Rotate PDF | Yes | Yes | Yes | `real/test_page_tools.py::test_rotate_real_files` · `engine/page_tools_test.dart::organize-pages and rotate-pdf` |
| Page Numbers | Yes | Yes | Yes | `real/test_page_tools.py::test_page_numbers_real_files` · `engine/content_tools_test.dart::page-numbers and watermark are visible in the right place` |
| Watermark | Yes | Yes | Yes | `real/test_page_tools.py::test_watermark_real_files` · `engine/content_tools_test.dart::page-numbers and watermark are visible in the right place` |
| Crop PDF | Yes | Yes | Yes | `real/test_page_tools.py::test_crop_real_files` · `engine/content_tools_test.dart::crop-pdf cuts what the user sees` |
| Edit PDF | Yes | Yes | Yes | `real/test_edit_tools.py::test_edit_text_and_shapes_real_files` · `engine/content_tools_test.dart::edit-pdf draws at the chosen place` |
| PDF Forms | Yes | Yes | Yes | `real/test_edit_tools.py::test_pdf_forms_real_files` · `engine/content_tools_test.dart::fills text, checkbox and dropdown fields` |
| Unlock PDF | Yes | Yes | Yes | `real/test_security_tools.py::test_unlock_real_files` · `engine/page_tools_test.dart::says when there is no protection` |
| Protect PDF | Yes | Yes | No, website only | `real/test_security_tools.py::test_protect_and_unlock_real_files` |
| Sign PDF | Yes | Yes | Yes | `real/test_document_tools.py::test_sign_digitally_real_files` · `engine/content_tools_test.dart::sign-pdf puts the signature at the chosen place` |
| Redact PDF | Yes | Yes | No, website only | `real/test_security_tools.py::test_redact_text_real_files` |
| Compare PDF | Yes | Yes | Yes | `real/test_document_tools.py::test_compare_same_file_real_files` · `engine/content_tools_test.dart::finds no difference in the same file` |
| Convert PDF to PDF/A | Yes | Yes | No, website only | `real/test_pdfa.py::test_result_is_pdfa_and_looks_the_same` |
| Scan to PDF | Yes | Yes | Yes | `real/test_document_tools.py::test_images_to_pdf_match_the_source_real_files` · `engine/image_tools_test.dart::scan-to-pdf turns pages and cleans the background` |
| OCR PDF | Yes | Yes | No, website only | `real/test_document_tools.py::test_ocr_scan_real_files` |
| AI Summarizer | In development | In development | Planned | — |
| Translate PDF | In development | In development | Planned | — |

## 2. Problems in the brief

### Phase 1: `d55341c`

| Problem | State | Test |
| --- | --- | --- |
| Four fixed lists of "available" tools | Fixed: evidence file and `scripts/validate_catalog.py` | `test_contracts_and_catalog.py`, `contracts.test.ts`, `tool_test.dart` |
| Status per platform | Fixed | `scripts/validate_catalog.py` |
| Tools without proof shown as available | Fixed | the same |
| Copies of the tool list, missing catalog in the image | Fixed. The API starts in its image, and it refuses to start without the catalog | `test_contracts_and_catalog.py` |
| Unsupported tools queued forever | Fixed: 422 `TOOL_NOT_AVAILABLE` | `test_jobs.py` |
| Privacy page | Rewritten, and checked against the code again after Phase 3 and 7 | Read by hand |

### Phase 2: `7d86842` to `812b453`

| Problem | State | Test in `backend/tests/real` |
| --- | --- | --- |
| Regex parsing of PDFs | Removed. All tools use `open_document()` | All |
| Deleted pages stay in the file | Fixed, and more traces found in `919cee8` | `test_page_tools.py`, `test_deleted_pages.py` |
| Inherited size and rotation | Fixed | `test_page_tools.py` |
| Invisible page numbers and watermarks | Fixed | `test_page_tools.py` |
| Compress, Repair | Fixed | `test_document_tools.py`, `test_security_tools.py` |
| Protect and Unlock | Fixed: AES-256, and unlocking RC4, AES-128 and AES-256 | `test_security_tools.py` |
| Redaction leaks | Fixed: pages become images, and the file is searched afterwards | `test_security_tools.py` |
| Sign, Compare | Fixed | `test_document_tools.py` |
| PDF to JPG, images to PDF, OCR | Fixed | `test_document_tools.py` |
| PDF/A | Fixed: every result is checked by veraPDF | `test_pdfa.py` |
| Edit and Forms on object streams | Fixed | `test_edit_tools.py` |
| Tamil text | Fixed in `e85d2de`. The first version placed some vowel signs wrongly | `test_text_drawing.py` |

### Phase 3: `7d968fa`

All twelve items are fixed. The tests are in `backend/tests/test_job_safety.py`: 20 jobs run exactly once
on two workers, a killed worker is replaced, the freeze and decompression files fail while the server
answers, passwords are stored nowhere, and expired files disappear without a restart.

### Phase 4: `dde7b48`, `594b4bf`, `4ce6cc7`

| Problem | State | Test |
| --- | --- | --- |
| Addresses in the API contract | Fixed: generated from the server | `test_openapi_and_sessions.py` |
| `httpx`, package discovery | Fixed | The installation from a fresh clone |
| Weak production settings | Fixed: the server refuses to start | `test_job_safety.py::test_production_refuses_weak_settings` |
| Images | Done: they build, the system starts, and the API reports a running worker | GitHub check "Docker images" |
| Next.js 16, React 19, Zod 4 | Done, 0 advisories | `scripts/check.py audit` |
| Sign-in | Done | `website/e2e/session.spec.ts` |
| One flow for all tools, contact form, links, content policy | Done | `website/e2e`, `website/tests` |

### Phase 5: `046dd8d` to `8575322`

| Tools | State | Test |
| --- | --- | --- |
| Word, PowerPoint, Excel to PDF | Done | `test_office_tools.py` |
| HTML to PDF | Done. It cannot reach addresses or local files | `test_html.py` |
| PDF to Word, Excel, PowerPoint, Markdown | Done, with their limits shown | `test_office_tools.py` |
| AI Summarizer, Translate PDF | Finished, but `in_development`. Tested with a fake provider, and once with a real one | `test_ai_tools.py` |

### Phase 6: `e90daf0`, `3e76d14`, `6daf211`, `f8fab93`

| Problem | State | Test |
| --- | --- | --- |
| No Android and iOS projects | Added. Android builds. **iOS was not built** | Release build |
| No file picker | Fixed on every tool and in the viewer | `app_test.dart`, emulator |
| Real rendering, object streams, encrypted files | Fixed with PDFium | `mobile/test/engine` |
| Long work, cancel, no uploads | Fixed. The Android release has no internet permission | `app_test.dart`, `platform_test.dart` |
| Icon, name, splash screen, signing | Done | Emulator |
| "Open with" and "Share to" | Done on Android | Emulator |

### Phase 7: `1f90dbf`, `4e96642`, `267aa59`, `919cee8`

CI, metrics, readiness, documentation and the review are done. What the review found:

| Found | Fixed with test |
| --- | --- |
| A misspelled setting was ignored, and the job "succeeded" | `test_no_false_success.py` |
| A watermark without text became "CONFIDENTIAL". Turning by 0 degrees and a crop that cuts nothing "succeeded" | `test_no_false_success.py` |
| Redaction with several texts did not say which ones it had not found | `test_no_false_success.py` |
| Redacted text stayed in encoded link addresses and in the camera data of photos | `test_security_tools.py` |
| Names of layers, answered comments and shared patterns of deleted pages stayed in the file | `test_deleted_pages.py` |
| A 150 MB request that is not an upload filled the memory of the API | `test_hostile_requests.py` |
| The published API contract depended on the version of Python. The first fix missed one of the names | `test_openapi_and_sessions.py`, on Python 3.11 and 3.13 |
| With LibreOffice 26.2, a linked picture in an old `.doc` file made the server contact its address. LibreOffice 24.2 does not do this, so only GitHub showed it | `test_office_tools.py::test_documents_cannot_load_urls_or_local_files` |
| HTML to PDF did not find Chromium in its default folder. The first run on GitHub showed it | `test_html.py::test_browser_in_its_usual_folder` |
| "Open with" showed "Page Not Found" on Android | `mobile/test/app/platform_test.dart` |

Reading the files and jobs of another user failed on every address of the API (`test_hostile_requests.py`).

## 3. Commands and results

From a fresh clone, with new environments:

```bash
python scripts/check.py
```

| Part | Result |
| --- | --- |
| Contracts, licences, secrets | Passed |
| Audit | Passed: 0 npm advisories, and only the Pillow advisory named in section 4 |
| Backend | 937 passed (Python 3.13), Ruff and Mypy clean |
| Real-file matrix | 486 combinations, 0 unexpected |
| Website | 116 tests, types, lint and production build passed |
| Browser | 37 passed |
| Mobile | 213 tests and the analysis passed. The first run stopped at the formatting of one new test file. After that was corrected, this part was run again |
| Android | Release APK and AAB built |
| Docker | Not run here, because there is no Docker service. GitHub runs it, see below |

Also run:

| Check | Result |
| --- | --- |
| Backend tests on Python 3.11, as an ordinary user | 938 passed |
| `flutter build apk --release` | Built, 77 MB, for three processor types |
| `flutter build appbundle --release` | Built, 67 MB |
| APK on an Android 10 emulator, network off | Works, described below |

Both release files were signed with a throwaway test key for this check. They are not for the store.

On the emulator, by tapping through the released app: chose `report.pdf` in the system file picker,
removed page 2, opened the result, saved it to Downloads, and opened the share sheet. The saved file was
then checked on the computer: 2 pages, valid, nothing of page 2 left, original unchanged. Opening a PDF
from another app and sharing one to the app also worked, with a Tamil file name, and a damaged file gave
a clear error. PDF to JPG made two images. The other 16 mobile tools ran in the automated tests on
Linux, not on the emulator.

## 4. Not built, not run, not verified

| What | Why |
| --- | --- |
| Tools inside the Docker images | GitHub checks that the system starts and is ready. No document was processed in the containers |
| iOS app | Needs a Mac with Xcode. The Swift code was never compiled |
| App on a real phone, camera, other Android versions | Only one emulator (Android 10, without hardware acceleration) was possible |
| AI tools in a deployment | No key. A real provider was tried once, with our own test text |
| Results in Microsoft Office and Adobe Acrobat | Not available here. LibreOffice, PDFium, qpdf, Poppler and veraPDF were used |
| Memory limit of jobs on Windows | It only works on Linux |

One condition of the brief cannot be met: Pillow has no release without `CVE-2026-137940`. Version 13.0.0
is pinned, the affected part (`ImageMath`) is not used, and a check fails as soon as a fixed release exists.

## 5. Tests that were corrected

No test was skipped or disabled.

| Test | Why it was wrong |
| --- | --- |
| The four lists of available tools | They forced 23 tools to be "available" without proof |
| `test_phase10_security.py` | Expected RC4, a black box over text that stayed in the file, OCR text sent by the client, and success when unlocking an unprotected file |
| `test_phase11_editing_forms.py` | Searched raw bytes for text. Now it reads the text of the result |
| `test_phase12_signatures_comparison.py` | Searched raw bytes, and sent a setting that never did anything |
| `test_phase13_optimization_accessibility.py` | Accepted wrong PDF/A marks, a fake signature and a self-made PDF/A verdict |
| `test_parity_operations.py`, `test_standard_engine.py`, `test_pre_phase15_remediation.py` | Expected results of the old engine |
| `test_cross_platform_parity.py` | Expected ten finished tools to be missing |
| Tests of jobs | Used the job lists in memory that the brief removed. Now they use the database and the worker |
| `test_storage.py` | Refused a truncated PDF at upload. Repair needs such files |
| `test_final_audit_fixes.py` | Used a weak production key, and could fail when a minute ended |
| `test_conversions.py` | Accepted Office files without slide or sheet lists, and called a line of text a table |
| `auth-client.test.ts` | Expected the refresh token in the page. It is a cookie now |
| Old Dart engine tests | Deleted together with the engine they tested. 142 tests in `mobile/test/engine` and `app_test.dart` replace them |
| `tool_test.dart`, `components_test.dart`, `widget_test.dart` | Said that a planned tool works offline, and expected old texts |

## 6. Actions for the owner

1. Try some documents in the Docker system before you publish it. [How to deploy](../deployment.md)
2. Create the Android release key and store it safely. Without it, the app can never be updated.
3. Build the iOS app on a Mac, with an Apple developer account.
4. Try the Android app on a real phone, with the camera.
5. Decide on an AI provider and add its key. Then test both AI tools before they become available.
6. Set `AUTH_SECRET_KEY` and `JOB_SECRETS_KEY` for production, and use an encrypted disk.
7. Review and merge the pull request. Nothing was merged or deployed.
