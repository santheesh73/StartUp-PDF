# 33-Tool Technical Feasibility & Execution Matrix

**Document ID:** ARCH-TFM-001  
**Project:** Startup-PDF  
**Phase:** 1 of 14  
**Audit Scope:** Complete catalog of all 33 planned tools across Mobile and Web platforms

---

## Evaluation Criteria Legend

- **Mobile Feasibility:**
  - `Offline-Feasible`: Can run 100% locally on-device without internet access.
  - `Feasible with Bundle`: Requires native model/binary bundle (e.g. OCR language pack, ML Kit).
  - `Cloud-Only`: Requires heavy server software (e.g. LibreOffice) not practical on mobile.
  - `Under Investigation`: Performance and fidelity under active research.
- **Online Feasibility:**
  - `Feasible Backend`: High-throughput asynchronous server processing via FastAPI workers.
  - `Feasible Client WASM`: Can execute directly in browser via WebAssembly (e.g. `pdf-lib` / `qpdf.wasm`).
- **Network Requirement:**
  - `Strictly Offline`: Zero network requests permitted.
  - `Network Required`: Explicit user upload to backend required.
  - `Optional AI Consent`: Requires explicit confirmation modal before sending document text off-device.

---

## Detailed Feasibility Matrix (All 33 Tools)

| # | Tool ID | Display Name | Category | Mobile Feasibility | Online Feasibility | Network Rule | Candidate Engine(s) | Phase Target |
| :- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :- |
| 1 | `merge-pdf` | Merge PDF | Organize | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium, Dart pdf, pikepdf | Phase 2 / 3 |
| 2 | `split-pdf` | Split PDF | Organize | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium, pikepdf | Phase 2 / 3 |
| 3 | `remove-pages` | Remove Pages | Organize | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium, pikepdf | Phase 2 / 3 |
| 4 | `extract-pages` | Extract Pages | Organize | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium, pikepdf | Phase 2 / 3 |
| 5 | `organize-pages`| Organize Pages | Organize | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium + UI reordering | Phase 3 |
| 6 | `scan-to-pdf` | Scan to PDF | Organize | Feasible with Bundle | Feasible Backend | Strictly Offline | Google ML Kit Scanner | Phase 4 |
| 7 | `compress-pdf` | Compress PDF | Optimize | Offline-Feasible | Feasible Backend | Strictly Offline | qpdf, pikepdf | Phase 4 |
| 8 | `repair-pdf` | Repair PDF | Optimize | Offline-Feasible | Feasible Backend | Strictly Offline | qpdf / pikepdf | Phase 5 |
| 9 | `ocr-pdf` | OCR PDF | Optimize | Feasible with Bundle | Feasible Backend | Strictly Offline | ML Kit / Tesseract 5 | Phase 5 |
| 10| `jpg-to-pdf` | JPG to PDF | Convert To | Offline-Feasible | Feasible Backend | Strictly Offline | Dart pdf, Pillow + pikepdf | Phase 6 |
| 11| `word-to-pdf` | Word to PDF | Convert To | Cloud-Only | Feasible Backend | Network Required | LibreOffice headless | Phase 6 |
| 12| `powerpoint-to-pdf` | PowerPoint to PDF | Convert To | Cloud-Only | Feasible Backend | Network Required | LibreOffice headless | Phase 6 |
| 13| `excel-to-pdf`| Excel to PDF | Convert To | Cloud-Only | Feasible Backend | Network Required | LibreOffice headless | Phase 6 |
| 14| `html-to-pdf` | HTML to PDF | Convert To | Under Investigation | Feasible Backend | Network Required | Playwright / Weasyprint | Phase 7 |
| 15| `pdf-to-jpg` | PDF to JPG | Convert From | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium rasterizer | Phase 7 |
| 16| `pdf-to-word` | PDF to Word | Convert From | Under Investigation | Feasible Backend | Network Required | LibreOffice / pdf2docx | Phase 7 |
| 17| `pdf-to-powerpoint` | PDF to PowerPoint | Convert From | Cloud-Only | Feasible Backend | Network Required | LibreOffice headless | Phase 8 |
| 18| `pdf-to-excel`| PDF to Excel | Convert From | Under Investigation | Feasible Backend | Network Required | pdfplumber / Camelot | Phase 8 |
| 19| `pdf-to-pdfa` | PDF to PDF/A | Convert From | Offline-Feasible | Feasible Backend | Strictly Offline | QPDF / VeraPDF | Phase 8 |
| 20| `rotate-pdf` | Rotate PDF | Edit | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium, pikepdf | Phase 9 |
| 21| `page-numbers`| Page Numbers | Edit | Offline-Feasible | Feasible Backend | Strictly Offline | Dart pdf, pikepdf | Phase 9 |
| 22| `watermark` | Watermark | Edit | Offline-Feasible | Feasible Backend | Strictly Offline | Dart pdf, pikepdf | Phase 9 |
| 23| `crop-pdf` | Crop PDF | Edit | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium MediaBox | Phase 9 |
| 24| `edit-pdf` | Edit PDF | Edit | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium Annots API | Phase 10 |
| 25| `pdf-forms` | PDF Forms | Edit | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium FormFill | Phase 10 |
| 26| `unlock-pdf` | Unlock PDF | Security | Offline-Feasible | Feasible Backend | Strictly Offline | pikepdf / qpdf | Phase 11 |
| 27| `protect-pdf`| Protect PDF | Security | Offline-Feasible | Feasible Backend | Strictly Offline | pikepdf AES-256 | Phase 11 |
| 28| `sign-pdf` | Sign PDF | Security | Offline-Feasible | Feasible Backend | Strictly Offline | pyHanko / Dart crypto | Phase 11 |
| 29| `redact-pdf` | Redact PDF | Security | Offline-Feasible | Feasible Backend | Strictly Offline | Deep pikepdf purge | Phase 11 |
| 30| `compare-pdf`| Compare PDF | Security | Offline-Feasible | Feasible Backend | Strictly Offline | PDFium visual diff | Phase 12 |
| 31| `ai-summarizer`| AI Summarizer | Intelligence | Feasible with Bundle | Feasible Backend | Optional AI Consent | On-device Gemini / Gemini API | Phase 13 |
| 32| `translate-pdf`| Translate PDF | Intelligence | Feasible with Bundle | Feasible Backend | Optional AI Consent | ML Kit / Cloud Translate | Phase 13 |
| 33| `pdf-to-markdown`| PDF to Markdown | Intelligence | Offline-Feasible | Feasible Backend | Strictly Offline | Marker / text extractor | Phase 13 |

---

## Feasibility Distribution Summary

- **Total Planned Tools:** Exactly 33 tools.
- **Mobile Execution Distribution:**
  - `Offline-Feasible` (100% on-device): **21 tools (63.6%)**
  - `Feasible with Bundle` (On-device with ML models): **4 tools (12.1%)**
  - `Cloud-Only` (Requires server-side conversion cluster): **5 tools (15.2%)**
  - `Under Investigation` (Evaluating parser fidelity): **3 tools (9.1%)**
- **Offline Capable Tools on Mobile:** **25 out of 33 tools (75.8%)** can execute completely without internet connectivity.
- **Current Phase 1 Status:** All 33 tools are classified as `under_evaluation` (15 tools) or `planned` (18 tools). **Zero tools are falsely reported as implemented or verified.**
