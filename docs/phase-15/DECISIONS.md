# Phase 15 decisions

| # | Decision | Reason |
| --- | --- | --- |
| 1 | Edit PDF and PDF Forms were also set to `in_development` in Phase 1. Only Organize Pages stayed available. | The brief kept all three, but the new real-file tests failed: edited files contain a duplicated font key (qpdf reports it as damage) and flattened forms do not match. Rule 2 wins. |
| 2 | Development and tests can set `ALLOW_UNVERIFIED_TOOLS=true` to run tools that have not passed their gate. Production refuses to start with it. | Job lifecycle tests need a working tool while statuses change. |
| 3 | Pillow is pinned to 13.0.0 although `CVE-2026-137940` lists it. | The advisory covers every release and names no fixed version. All older releases have many more advisories. The flaw needs `ImageMath` with a 32-bit integer image from a TIFF. We never use `ImageMath` and only decode JPEG, PNG, WebP and BMP. A test enforces both. |
| 4 | The six Office converters built on `claude/eager-knuth-ksxqcv` before this brief will be brought in during Phase 5. | They must meet the stricter rules here first. |
| 5 | Noto Sans fonts for Latin and nine Indian scripts are bundled (OFL 1.1). | Added text must render without fonts installed on the server. |
| 6 | veraPDF 1.30.4 (command line) is used from Maven Central. It runs as a separate program. | It is dual-licensed GPL-3.0 / MPL-2.0. We use it under MPL-2.0 and do not link to it. |
| 7 | A tool becomes available on the server after its real-file tests pass, and on the website only after a browser test has run it (Phase 4). Organize Pages keeps its earlier website status until then. | A page can still send wrong settings. Compare, for example, submits only one file today. |
| 8 | All tools except Repair refuse a file whose page contents were cut off (`INVALID_PDF`). | The result would hold blank pages. Repair names the pages without content. |
| 9 | Compress returns the rewritten file if the original was damaged, even if it is not smaller, and says so. | Returning the original would return a damaged file. |
| 10 | Text is searched with PDFium and with our own normalised search. | PDFium alone misses text that is split or spelled with ligatures. |
| 11 | Redaction also removes bookmarks and links that lead to redacted pages. | Their titles and names can repeat the hidden text. |
| 12 | Protect creates a random owner password if none is given. Unlock accepts the user or the owner password and refuses files without protection. | An empty owner password would allow anyone to remove the restrictions. An unchanged file must not count as success. |
| 13 | Images become pages at 150 pixels per inch. | Usual for phone photos. The page size can be chosen instead. |
| 14 | Crop hides the margin and says that the content is still in the file. | That is what the PDF crop box does. Redact is the tool for removal. |
| 15 | OCR skips pages that already have at least 50 characters. | A second text layer would double the text in searches. |
| 16 | Highlights and notes are real annotations. Replace Text fails if it cannot replace the text. | No partial success. |
| 17 | Saving a form removes XFA data. | Otherwise some programs would show the old values. |
| 18 | PDF/A defaults to level 2b. The result is returned only if veraPDF accepts it. Missing standard fonts are replaced with Liberation fonts (OFL). Attachments stay only in 3b. | These are the rules of the standard. |
| 19 | Accessibility repair refuses alternative texts for images. | The old code accepted them and did nothing. |
| 20 | One job may use 2 GB of memory and 300 seconds. Both are settings. | Recognising text on a long scan takes minutes. |
| 21 | All job settings are encrypted, not only passwords. | Text to redact or to add can be as private as a password. |
| 22 | Jobs that were unfinished when the database is migrated fail with `JOB_INTERRUPTED`. | Their settings held secrets in plain text, which the migration removes. |
| 23 | Callers without an account are told apart by the files they use, whose ids are random and secret. | An address can belong to many people, so it cannot scope an idempotency key. |
| 24 | A lost worker is noticed after 30 seconds without a heartbeat. A job is retried twice. | Workers report every 5 seconds. |
| 25 | A worker that is asked to stop gives its unfinished jobs back to the queue. | Updates then lose no work. |
| 26 | 30 uploads each minute, and 500 MB of stored files for each user or address. | Both are settings. |
| 27 | In development, a random key for job settings is created next to the database. Production requires `JOB_SECRETS_KEY`. | The API and the worker need the same key. |
| 28 | A tool that does not need to unpack a decompression bomb may succeed on it. Tools that must unpack it stop at the memory limit. | Rotating such a file is harmless and correct. |
