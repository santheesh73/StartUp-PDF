"""Describe a downloaded result as JSON, read with libraries and not with the website."""

import json
import sys
import zipfile
from pathlib import Path

import pikepdf
import pypdfium2 as pdfium
from docx import Document
from openpyxl import load_workbook


def office_text(path: Path, names: list[str]) -> str:
    if "word/document.xml" in names:
        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    if "xl/workbook.xml" in names:
        rows = load_workbook(path).worksheets[0].iter_rows(values_only=True)
        return "\n".join("|".join(map(str, row)) for row in rows)
    return ""


def describe(path: Path, password: str, words: list[str]) -> dict[str, object]:
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
        return {"entries": names, "office": office_text(path, names)}
    try:
        pikepdf.open(path).close()
        locked = False
    except pikepdf.PasswordError:
        locked = True
    with pikepdf.open(path, password=password) as pdf:
        problems = pdf.check_pdf_syntax()
        everything = b""
        for item in pdf.objects:
            if not isinstance(item, pikepdf.Object):
                continue  # A bare number
            everything += item.unparse(resolved=True)
            if isinstance(item, pikepdf.Stream):
                try:
                    everything += item.read_bytes()
                except pikepdf.PdfError:
                    everything += item.read_raw_bytes()
        fields = {}
        form = pdf.Root.get("/AcroForm")
        for field in form.get("/Fields", []) if form is not None else []:
            fields[str(field.get("/T", ""))] = [str(field.get("/FT")), str(field.get("/V", ""))]
        boxes = [[float(v) for v in page.cropbox] for page in pdf.pages]
        rotations = [int(page.rotation) for page in pdf.pages]
        level = pdf.open_metadata().pdfa_status
        revision = pdf.encryption.R if pdf.is_encrypted else None
    document = pdfium.PdfDocument(path, password=password or None)
    try:
        texts, dark = [], []
        for page in document:
            texts.append(page.get_textpage().get_text_range())
            histogram = page.render(scale=0.5).to_pil().convert("L").histogram()
            dark.append(sum(histogram[:240]) / sum(histogram))
    finally:
        document.close()
    return {
        "locked": locked, "problems": problems, "texts": texts, "dark": dark, "boxes": boxes,
        "rotations": rotations, "fields": fields, "pdfa": level, "revision": revision,
        "found": [word for word in words if word.encode() in everything],
    }


print(json.dumps(describe(Path(sys.argv[1]), sys.argv[2], sys.argv[3:])))
