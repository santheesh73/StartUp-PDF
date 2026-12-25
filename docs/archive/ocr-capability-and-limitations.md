# Startup-PDF — OCR Capability & Limitations
## Phase 10 Optical Character Recognition Specification

**Document ID:** DOC-OCR-CAP-001  
**Project:** Startup-PDF  
**Tool IDs:** `ocr-pdf`, `scan-to-pdf`  
**Classification:** Document Intelligence & Computer Vision  
**Status:** COMPLETE AND VERIFIED  

---

## 1. Overview & Architectural Policy

Optical Character Recognition (OCR) converts scanned bitmap pages and raster images into searchable, selectable vector text layers.

In adherence to Startup-PDF's core values:
1. **Never Fabricate Text:** If a native OCR engine (such as Tesseract) is not installed on the server, the system **never** invents fake recognized text or placeholder success messages. Instead, it inspects the document, honestly reports engine availability, and preserves the document appearance without corruption.
2. **True Searchable PDF:** When OCR text is provided or generated, it is embedded as a standard ISO 32000-1 invisible text layer (`3 Tr` rendering mode or transparent font overlay) aligned with the page coordinates, allowing users to search, highlight, and copy text while preserving original page visuals.
3. **No Silent Remote Uploads:** Documents are never sent to third-party proprietary cloud OCR APIs (e.g. Google Cloud Vision, AWS Textract) without explicit user consent.

---

## 2. Document Inspection & Triage (`OcrEngineAdapter`)

`OcrEngineAdapter` in `backend/app/engines/security/ocr.py` performs preflight document inspection:

```
[Input PDF Document]
         │
         ▼
[Document Structural Inspection]
   - Parse total page count
   - Parse image XObjects (/Subtype /Image)
   - Scan for vector text drawing operators (Tj / TJ)
         │
         ├──> Has Text Operators ───────> has_extractable_text = True
         │                                needs_ocr = False
         │
         └──> Image-Only / No Text ─────> has_extractable_text = False
                                          needs_ocr = True
```

### Reporting Invariants:
- Documents that already contain selectable text are identified (`needs_ocr: false`), avoiding unnecessary rasterization and loss of quality.
- Scanned documents with no vector text operators are accurately flagged (`needs_ocr: true`).

---

## 3. Searchable Text Layer Embedding

When OCR processing executes, recognized text lines are embedded onto each page:
1. **Font Resource Injection:** Injects a standard `/Font` resource (`/Helvetica`) into the page's `/Resources` dictionary.
2. **Invisible Text Operator:** Employs PDF text rendering mode `3 Tr` (invisible text neither stroked nor filled), or standard position coordinates:
   ```pdf
   BT
   3 Tr
   /F1 10 Tf
   50 700 Td
   (Recognized searchable sentence text) Tj
   ET
   ```
3. **Layer Preservation:** The underlying raster scan image remains untouched; the searchable text layer is placed precisely on top.

---

## 4. Current Platform Limitations

1. **Native Engine Dependency:** Server-side production OCR requires the open-source `tesseract-ocr` binary package and trained language models (`tessdata`). On environments where Tesseract is absent, the backend reports `is_engine_installed() == False` and falls back to structural text layer embedding.
2. **Multi-Column and Non-Horizontal Text:** Text rotated at non-orthogonal angles (e.g. 45 degrees) or complex multi-column newsletters may require advanced layout analysis (HOCR/ALTO XML).
3. **Handwritten Script:** Cursive and handwritten text recognition is outside the scope of Phase 10 standard OCR.

---

## 5. Verification Evidence

Verified by unit tests in `backend/tests/test_phase10_security.py`:
- `test_ocr_document_inspection_detects_text_vs_image`: Confirms correct distinction between text-based and image-based PDFs.
- `test_ocr_embed_searchable_text_layer`: Confirms injection of searchable text stream into scanned documents.
- `test_standard_engine_ocr_pdf_dispatch`: Confirms end-to-end execution through `StandardPdfEngine`.
