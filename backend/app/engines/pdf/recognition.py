"""Text recognition with the Tesseract command line program."""

import os
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from app.engines.pdf.document import InvalidParameters, ToolError

DPI = 300
PAGE_TIMEOUT = 120


def _program() -> str:
    found = shutil.which("tesseract")
    if not found:
        raise ToolError("Text recognition is not installed on this server.",
                        "OCR_ENGINE_UNAVAILABLE")
    return found


def languages() -> list[str]:
    """Installed languages. Empty if Tesseract is missing."""
    found = shutil.which("tesseract")
    if not found:
        return []
    done = subprocess.run([found, "--list-langs"], capture_output=True, text=True, timeout=30)
    names = [line.strip() for line in done.stdout.splitlines()[1:]]
    return sorted(n for n in names if n and n != "osd")


def check_language(value: object) -> str:
    _program()
    language = str(value or "eng").strip().lower()
    parts = language.split("+")
    if len(parts) > 3 or not all(re.fullmatch(r"[a-z_]{3,12}", p) for p in parts):
        raise InvalidParameters("'language' must look like eng or eng+tam.")
    installed = languages()
    missing = [p for p in parts if p not in installed]
    if missing:
        raise ToolError(
            f"This language is not installed: {', '.join(missing)}.",
            "OCR_LANGUAGE_UNAVAILABLE",
            {"availableLanguages": installed},
        )
    return language


def text_layer(image: Image.Image, language: str, folder: Path, dpi: int = DPI) -> bytes:
    """Recognize the text of a page. Returns a PDF page that holds only invisible text."""
    source, target = folder / "page.png", folder / "page"
    image.save(source)
    try:
        subprocess.run(
            [_program(), str(source), str(target), "-l", language, "--dpi", str(dpi),
             "-c", "textonly_pdf=1", "pdf"],
            capture_output=True, check=True, timeout=PAGE_TIMEOUT,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        )
        return target.with_suffix(".pdf").read_bytes()
    except subprocess.TimeoutExpired as err:
        raise ToolError("Text recognition took too long.", "OCR_TIMEOUT") from err
    except (subprocess.CalledProcessError, OSError) as err:
        raise ToolError("Text recognition failed.", "OCR_FAILED") from err
