# Startup-PDF — Phase 14 Performance & Scalability Report

**Document ID:** PERF-PHASE-14-001  
**Project:** Startup-PDF  
**Date:** 2026-11-30  
**Environment:** Windows host, Python 3.14, `tracemalloc` & `time.perf_counter()`

---

## 1. Measured PDF Processing Benchmarks

All measurements were recorded directly against `StandardPdfEngine`, `PdfCompressionEngine`, `PdfArchivalEngine`, `PdfAccessibilityEngine`, and `PdfComparisonEngine` using synthetic multi-page PDFs from `SamplePdfFixtures`:

| Benchmark Case | Input Size | Output Size | Execution Time | Peak Python Memory |
|---|---|---|---|---|
| `rotate-pdf` (2 pages) | 609 B | 599 B | 4.17 ms | 137.0 KB |
| `rotate-pdf` (25 pages) | 3,250 B | 3,262 B | 18.46 ms | 143.8 KB |
| `rotate-pdf` (100 pages) | 11,886 B | 11,972 B | 21.88 ms | 175.3 KB |
| `compress-pdf` (25 pages) | 3,250 B | 3,250 B | 2.47 ms | 24.8 KB |
| `pdf-to-pdfa` (25 pages) | 3,250 B | 4,608 B | 1.53 ms | 24.4 KB |
| `accessibility/inspect` (25 pages) | 3,250 B | N/A | 1.36 ms | 17.9 KB |
| `compare-pdf` (25 vs 25 pages) | 3,250 B | N/A | 26.04 ms | 64.8 KB |

---

## 2. Scalability & Concurrency Findings

- **Website Production Bundle:** `next build` generated all 44 static/SSG routes; shared first-load JS is `87.3 kB`, and workspace route `/workspace` is `163 kB` total first-load JS.
- **Backend Concurrency:** `JobService` bounds concurrent background tasks with `asyncio.Semaphore(MAX_CONCURRENT_JOBS=4)` and `PROCESSING_TIMEOUT_SECONDS=60`.
- **Scaling Limitation:** Because `JobService` stores `_job_store` in process memory, `uvicorn` must run with `--workers 1` in single-node deployments until migrated to Redis/PostgreSQL for multi-worker horizontal scaling.
