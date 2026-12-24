"""Shared checks for tool results on real files."""

import asyncio
import io
import os
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pikepdf
import pypdfium2 as pdfium
from pdfminer.converter import TextConverter
from pdfminer.layout import LAParams
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage
from PIL import Image

from app.engines.adapters.standard_engine import StandardPdfEngine
from app.engines.pdf.registry import TOOLS


def run_tool(
    tool_id: str, inputs: Path | list[Path], output: Path, **parameters: Any
) -> dict[str, Any]:
    paths = inputs if isinstance(inputs, list) else [inputs]
    before = [p.read_bytes() for p in paths]
    result = asyncio.run(
        StandardPdfEngine().process_job(
            tool_id=tool_id,
            input_paths=[str(p) for p in paths],
            output_path=str(output),
            parameters=parameters,
        )
    )
    assert [p.read_bytes() for p in paths] == before, "The original file was changed"
    return result


def run(tool: str, inputs: Path | list[Path], output: Path, **parameters: Any) -> dict[str, Any]:
    paths = inputs if isinstance(inputs, list) else [inputs]
    before = [p.read_bytes() for p in paths]
    result = TOOLS[tool](paths, output, parameters)
    assert [p.read_bytes() for p in paths] == before, "The original file was changed"
    return result


def render(path: Path, page: int = 1, scale: float = 1.0, password: str | None = None) -> Any:
    """Draw a page (1-based) as an RGB array, the way a viewer shows it, forms included."""
    pdf = pdfium.PdfDocument(path, password=password)
    try:
        pdf.init_forms()
        return np.asarray(pdf[page - 1].render(scale=scale).to_pil().convert("RGB")).copy()
    finally:
        pdf.close()


def difference(a: Any, b: Any) -> float:
    """Share of pixels that differ clearly between two renderings (1.0 if sizes differ)."""
    if a.shape != b.shape:
        return 1.0
    return float((np.abs(a.astype(int) - b.astype(int)).max(axis=2) > 48).mean())


def page_text(path: Path, page: int, password: str = "") -> str:
    """Extract text with pdfminer, a second library that no tool uses to write PDFs."""
    output, resources = io.StringIO(), PDFResourceManager()
    device = TextConverter(resources, output, laparams=LAParams())
    data = io.BytesIO(path.read_bytes())
    for found in PDFPage.get_pages(data, pagenos={page - 1}, password=password):
        found.rotate = 0  # pdfminer splits the lines of turned pages into single letters
        PDFPageInterpreter(resources, device).process_page(found)
    return output.getvalue()


def pdfium_text(path: Path, page: int, password: str | None = None) -> str:
    pdf = pdfium.PdfDocument(path, password=password)
    try:
        return str(pdf[page - 1].get_textpage().get_text_bounded())
    finally:
        pdf.close()


def assert_valid_output(
    path: Path,
    pages: int,
    texts: dict[int, str | list[str]] | None = None,
    password: str = "",
) -> None:
    """The file opens cleanly, every page renders and the expected text is still there."""
    with pikepdf.open(path, password=password) as pdf:
        problems = [str(p) for p in pdf.check_pdf_syntax()]
        assert problems == [], problems
        assert len(pdf.pages) == pages
    for number in range(1, pages + 1):
        assert render(path, number, 0.5, password or None).size > 0
    for number, expected in (texts or {}).items():
        text = page_text(path, number, password)
        for item in [expected] if isinstance(expected, str) else expected:
            assert item in text, f"{item!r} is missing from page {number}"


def _strings(obj: Any, depth: int = 0) -> list[bytes]:
    if isinstance(obj, pikepdf.String):
        return [bytes(obj), str(obj).encode("utf-8", "replace")]
    if isinstance(obj, (pikepdf.Name,)):
        return [str(obj).encode()]
    if depth > 40:
        return []
    found: list[bytes] = []
    if isinstance(obj, (pikepdf.Dictionary, pikepdf.Stream)):
        for key, value in obj.items():
            found.append(str(key).encode())
            if not getattr(value, "is_indirect", False):
                found += _strings(value, depth + 1)
    elif isinstance(obj, pikepdf.Array):
        for value in obj:
            if not getattr(value, "is_indirect", False):
                found += _strings(value, depth + 1)
    return found


def leaks(path: Path, needle: str, password: str = "") -> list[str]:
    """Every place where the needle survives: any decompressed object or extracted text."""
    target = needle.encode()
    found = ["raw bytes"] if target in path.read_bytes() else []
    with pikepdf.open(path, password=password) as pdf:
        for obj in pdf.objects:
            parts = _strings(obj)
            if isinstance(obj, pikepdf.Stream):
                try:
                    parts.append(obj.read_bytes())
                except pikepdf.PdfError:
                    parts.append(obj.read_raw_bytes())
            if any(target in part for part in parts):
                found.append(f"object {obj.objgen}")
        pages = len(pdf.pages)
    for number in range(1, pages + 1):
        for reader in (page_text(path, number, password), pdfium_text(path, number, password)):
            if needle in reader.replace("\n", ""):
                found.append(f"text of page {number}")
    return found


def dark(image: Any, box: tuple[float, float, float, float], limit: int = 110) -> float:
    """Share of dark pixels in a box given as fractions (left, top, right, bottom)."""
    height, width = image.shape[:2]
    left, top, right, bottom = box
    part = image[int(top * height): int(bottom * height), int(left * width): int(right * width)]
    return float((part.max(axis=2) < limit).mean())


def to_image(array: Any) -> Image.Image:
    return Image.fromarray(array)


def read_image(array: Any) -> str:
    """Read the words in a picture with Tesseract, as a person would."""
    buffer = io.BytesIO()
    to_image(array).save(buffer, "PNG")
    done = subprocess.run(
        ["tesseract", "stdin", "stdout", "--dpi", "216"], input=buffer.getvalue(),
        capture_output=True, check=True, timeout=60,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},  # Parallel tests fight for the cores
    )
    return done.stdout.decode()
