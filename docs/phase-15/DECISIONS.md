# Phase 15 decisions

| # | Decision | Reason |
| --- | --- | --- |
| 1 | Edit PDF and PDF Forms were also set to `in_development` in Phase 1. Only Organize Pages stayed available. | The brief kept all three, but the new real-file tests failed: edited files contain a duplicated font key (qpdf reports it as damage) and flattened forms do not match. Rule 2 wins. |
| 2 | Development and tests can set `ALLOW_UNVERIFIED_TOOLS=true` to run tools that have not passed their gate. Production refuses to start with it. | Job lifecycle tests need a working tool while statuses change. |
| 3 | Pillow is pinned to 13.0.0 although `CVE-2026-137940` lists it. | The advisory covers every release and names no fixed version. All older releases have many more advisories. The flaw needs `ImageMath` with a 32-bit integer image from a TIFF. We never use `ImageMath` and only decode JPEG, PNG, WebP and BMP. A test enforces both. |
| 4 | The six Office converters built on `claude/eager-knuth-ksxqcv` before this brief will be brought in during Phase 5. | They must meet the stricter rules here first. |
| 5 | Noto Sans fonts for Latin and nine Indian scripts are bundled (OFL 1.1). | Added text must render without fonts installed on the server. |
| 6 | veraPDF 1.30.4 (command line) is used from Maven Central. It runs as a separate program. | It is dual-licensed GPL-3.0 / MPL-2.0. We use it under MPL-2.0 and do not link to it. |
