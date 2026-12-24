#!/usr/bin/env python3
"""Runs every tool on every real test file and prints what happened.

Run it from the backend folder's Python environment:
    python scripts/real_file_matrix.py --images some/folder

"ok" means: the result opens without errors, every page can be displayed, and the number of
pages is right. A code means that the tool refused the file with that error. The script fails
if a result is broken or an error is not one that is documented below. The tests in
backend/tests/real check what each tool must do in detail.
"""

import argparse
import os
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

import pikepdf  # noqa: E402
import pypdfium2 as pdfium  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from app.engines.isolation import run_isolated, run_tool  # noqa: E402
from app.engines.pdf.document import ToolError  # noqa: E402
from app.engines.pdf.registry import TOOLS  # noqa: E402
from tests.fixtures.real import ENCRYPTED, FILES, PASSWORD  # noqa: E402

HOSTILE = {"freeze.pdf", "bomb.pdf"}  # Each gets a process of its own
DAMAGED = {"truncated.pdf", "damaged_xref.pdf"}

# Errors that are right for a file, by tool. "*" stands for every tool or every file.
REFUSALS = {
    ("*", "freeze.pdf"): {"INVALID_PDF", "REPAIR_FAILED"},
    ("*", "bomb.pdf"): {"OUT_OF_MEMORY", "FILE_TOO_COMPLEX", "PROCESSING_TIMEOUT"},
    ("unlock-pdf", "*"): {"NOT_ENCRYPTED"},
    ("pdf-forms", "*"): {"NO_FORM_FIELDS"},
    ("ocr-pdf", "*"): {"TEXT_LAYER_EXISTS"},
    ("ocr-pdf", "bomb.pdf"): {"NO_TEXT_RECOGNIZED"},
    # A single page cannot be removed
    ("remove-pages", "form.pdf"): {"INVALID_PARAMETERS"},
    ("remove-pages", "bomb.pdf"): {"INVALID_PARAMETERS"},
    # A signature is added to the original file, so that file must be sound
    ("sign-pdf", "truncated.pdf"): {"SIGNING_FAILED"},
    ("sign-pdf", "damaged_xref.pdf"): {"SIGNING_FAILED"},
    ("pdf-to-pdfa", "truncated.pdf"): {"PDFA_NOT_POSSIBLE"},
    # There is no picture of these files that could be converted
    ("jpg-to-pdf", "truncated.pdf"): {"INVALID_IMAGE"},
    ("scan-to-pdf", "truncated.pdf"): {"INVALID_IMAGE"},
    ("jpg-to-pdf", "freeze.pdf"): {"INVALID_IMAGE"},
    ("scan-to-pdf", "freeze.pdf"): {"INVALID_IMAGE"},
    ("pdf-to-word", "*"): {"NO_TEXT_FOUND"},
    ("pdf-to-markdown", "*"): {"NO_TEXT_FOUND"},
    ("pdf-to-excel", "*"): {"NO_TABLES_FOUND", "NO_TEXT_FOUND"},
}


# These take Office or HTML files, or need an AI provider. See backend/tests/real
OTHER_FILES = {
    "word-to-pdf", "powerpoint-to-pdf", "excel-to-pdf", "html-to-pdf", "ai-summarizer",
    "translate-pdf",
}


OFFICE = {"docx": "word-to-pdf", "xlsx": "excel-to-pdf", "pptx": "powerpoint-to-pdf"}


def parameters(tool: str, name: str, pages: int, password: str) -> dict[str, Any]:
    last = max(1, pages)
    return {
        "split-pdf": {"ranges": "1" if pages < 2 else f"1; 2-{last}"},
        "extract-pages": {"pages": "1"},
        "remove-pages": {"pages": str(last)},
        "organize-pages": {"order": list(range(last, 0, -1))},
        "rotate-pdf": {"angle": 90, "pages": "1"},
        "crop-pdf": {"margins": {"top": 40, "left": 40, "right": 40, "bottom": 40}},
        "watermark": {"text": "ரகசியம் DRAFT", "opacity": 0.4, "rotation": 45},
        "protect-pdf": {"password": "matrix-password"},
        "unlock-pdf": {"password": password},
        "ocr-pdf": {"language": "eng"},
        "sign-pdf": {"signerName": "Matrix Signer", "mode": "digital"},
        "redact-pdf": {"regions": [
            {"pageNumber": 1, "x": 60, "y": 60, "width": 200, "height": 60}
        ]},
        "edit-pdf": {"operations": [{
            "type": "text", "pageNumber": 1, "text": "Added வணக்கம்", "x": 60, "y": 60,
            "fontSize": 20, "color": "#DC2626",
        }]},
        "pdf-forms": {"fieldValues": {"full_name": "Asha", "agree": True}, "flatten": True},
    }.get(tool, {})


def expected_pages(tool: str, pages: int) -> int | None:
    if tool in ("merge-pdf",):
        return pages * 2
    if tool in ("extract-pages",):
        return 1
    if tool == "remove-pages":
        return pages - 1
    return None if tool == "compare-pdf" else pages


def picture(path: Path, page: int = 0, password: str | None = None) -> Image.Image:
    if path.read_bytes()[:2] == b"\xff\xd8":
        return Image.open(path).convert("RGB")
    pdf = pdfium.PdfDocument(path, password=password)
    try:
        pdf.init_forms()
        return pdf[min(page, len(pdf) - 1)].render(scale=0.8).to_pil().convert("RGB")
    finally:
        pdf.close()


def check_pdf(path: Path, pages: int | None, password: str | None) -> str:
    with pikepdf.open(path, password=password or "") as pdf:
        problems = pdf.check_pdf_syntax()
        count = len(pdf.pages)
    if problems:
        return f"BROKEN: {str(problems[0])[:60]}"
    if pages is not None and count != pages:
        return f"WRONG PAGES: {count} instead of {pages}"
    document = pdfium.PdfDocument(path, password=password)
    try:
        for page in document:
            page.render(scale=0.3).to_numpy()
    finally:
        document.close()
    return "ok"


def one(tool: str, source: Path, images: Path | None) -> str:
    name = source.name
    password = PASSWORD if name in ENCRYPTED else ""
    try:
        with pikepdf.open(source, password=password) as pdf:
            pages = len(pdf.pages)
    except pikepdf.PdfError:
        pages = 0
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "out.pdf"
        inputs = [source]
        given = parameters(tool, name, pages, password)
        if tool in ("jpg-to-pdf", "scan-to-pdf"):  # Their input is a picture of the page
            photo = Path(folder) / "page.png"
            try:
                picture(source, 0, password or None).save(photo)
            except pdfium.PdfiumError:
                photo.write_bytes(source.read_bytes())
            inputs, pages = [photo], 1
        elif tool in ("merge-pdf", "compare-pdf"):
            inputs = [source, source]
        before = source.read_bytes()
        result = run_tool(tool, inputs, output, given)
        if source.read_bytes() != before:
            return "ORIGINAL CHANGED"
        opens_with = "matrix-password" if tool == "protect-pdf" else None
        kind = result["outputFormat"]
        if kind == "zip":
            with zipfile.ZipFile(output) as archive:
                archive.extractall(folder)
                members = [Path(folder) / n for n in archive.namelist()]
            status = "ok" if members else "EMPTY ZIP"
            for member in members:
                if member.suffix == ".pdf" and status == "ok":
                    status = check_pdf(member, None, None)
            shown = members[0]
        elif kind == "jpg":
            status, shown = "ok", output
        elif kind == "md":
            return "ok" if output.read_text(encoding="utf-8").strip() else "EMPTY"
        elif kind in OFFICE:  # LibreOffice must be able to open it
            document = output.rename(output.with_suffix(f".{kind}"))
            shown = Path(folder) / "shown.pdf"
            run_tool(OFFICE[kind], [document], shown, {})
            status = check_pdf(shown, pages if kind == "pptx" and pages else None, None)
        else:
            shown = output
            status = check_pdf(output, expected_pages(tool, pages) if pages else None, opens_with)
        if images is not None and status == "ok":
            right = picture(shown, 0, opens_with)
            try:
                left = picture(source, 0, password or None)
            except pdfium.PdfiumError:  # Too damaged to be shown
                left = Image.new("RGB", right.size, "white")
            sheet = Image.new(
                "RGB", (left.width + right.width + 30, max(left.height, right.height) + 30), "grey"
            )
            sheet.paste(left, (10, 20))
            sheet.paste(right, (left.width + 20, 20))
            ImageDraw.Draw(sheet).text((10, 4), f"{tool}: {name}", fill="white")
            sheet.save(images / f"{tool}__{source.stem}.png")
        return status


def several(tool: str, sources: list[Path], images: Path | None) -> list[tuple[str, str, str]]:
    found = []
    for source in sources:
        try:
            found.append((tool, source.name, one(tool, source, images)))
        except ToolError as err:
            found.append((tool, source.name, err.code))
        except MemoryError:
            found.append((tool, source.name, "OUT_OF_MEMORY"))
        except Exception as err:  # noqa: BLE001 - this is what the script looks for
            found.append((tool, source.name, f"FAILED: {type(err).__name__}"))
    return found


def run_group(group: tuple[str, list[Path], Path | None]) -> list[tuple[str, str, str]]:
    tool, sources, images = group
    try:
        return run_isolated(several, tool, sources, images, timeout=180)  # type: ignore
    except ToolError as err:
        return [(tool, source.name, err.code) for source in sources]


def is_right(tool: str, name: str, found: str) -> bool:
    if found == "ok":
        return not (name in ENCRYPTED and tool != "unlock-pdf" and tool not in (
            "jpg-to-pdf", "scan-to-pdf"
        ))
    allowed = {code for (t, n), codes in REFUSALS.items() for code in codes
               if t in ("*", tool) and n in ("*", name)}
    if name in ENCRYPTED and tool != "unlock-pdf":
        allowed.add("PASSWORD_REQUIRED")
    if name in DAMAGED:
        allowed.add("INVALID_PDF")
    return found in allowed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, help="save before and after pictures here")
    parser.add_argument("--tool", action="append", help="only this tool")
    parser.add_argument("--processes", type=int, default=min(4, os.cpu_count() or 1))
    options = parser.parse_args()
    if options.images:
        options.images.mkdir(parents=True, exist_ok=True)
    tools = options.tool or [t for t in TOOLS if t not in OTHER_FILES]
    sources = sorted(FILES.glob("*.pdf"))
    usual = [s for s in sources if s.name not in HOSTILE]
    groups = [(tool, part, options.images) for tool in tools for part in (
        usual[::2], usual[1::2], *([s] for s in sources if s.name in HOSTILE)
    )]
    wrong = 0
    with ThreadPoolExecutor(options.processes) as pool:
        results = [found for group in pool.map(run_group, groups) for found in group]
    print("| Tool | " + " | ".join(s.stem for s in sources) + " |")
    print("| --- |" + " --- |" * len(sources))
    for tool in tools:
        row = []
        for name, found in sorted(
            (n, f) for t, n, f in results if t == tool
        ):
            right = is_right(tool, name, found)
            wrong += not right
            row.append(found if right else f"**{found}**")
        print(f"| {tool} | " + " | ".join(row) + " |")
    print(f"\n{len(results)} combinations, {wrong} not as expected.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
