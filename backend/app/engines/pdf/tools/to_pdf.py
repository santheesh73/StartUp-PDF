"""Word, PowerPoint, Excel and HTML to PDF."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.engines.external import run_program
from app.engines.office.libreoffice import convert_to_pdf, without_network
from app.engines.office.package import EXCEL, POWERPOINT, WORD
from app.engines.pdf.document import InvalidParameters, ToolError, open_document


def word_to_pdf(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    return convert_to_pdf(inputs[0], output, parameters, WORD)


def powerpoint_to_pdf(
    inputs: list[Path], output: Path, parameters: dict[str, Any]
) -> dict[str, Any]:
    return convert_to_pdf(inputs[0], output, parameters, POWERPOINT)


def excel_to_pdf(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    return convert_to_pdf(inputs[0], output, parameters, EXCEL)


def html_to_pdf(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    page_size = str(parameters.get("pageSize") or "A4")
    if page_size not in ("A4", "Letter"):
        raise InvalidParameters("The page size must be A4 or Letter.")
    if b"<" not in inputs[0].read_bytes():
        raise ToolError("The file has no HTML.", "INVALID_HTML")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        result = Path(temp) / "page.pdf"
        # The last four tell Playwright where it has installed its browser. The browser itself
        # gets an empty home folder from html_printer.
        keep = (
            "PATH", "LD_LIBRARY_PATH", "PLAYWRIGHT_BROWSERS_PATH", "HOME", "XDG_CACHE_HOME",
            "LOCALAPPDATA",
        )
        try:
            done = run_program(
                [
                    *without_network(), sys.executable, "-m", "app.engines.html_printer",
                    str(inputs[0].resolve()), str(result), page_size,
                    "landscape" if parameters.get("landscape") is True else "portrait",
                ],
                timeout=settings.PROCESSING_TIMEOUT_SECONDS,
                cwd=Path(__file__).resolve().parents[4],
                env={
                    **{name: os.environ[name] for name in keep if name in os.environ},
                    "TMPDIR": temp, "CHROMIUM_PATH": settings.CHROMIUM_PATH,
                    "PYTHONDONTWRITEBYTECODE": "1",
                },
            )
        except subprocess.TimeoutExpired as err:
            raise ToolError("Printing the page took too long.", "PROCESSING_TIMEOUT") from err
        if done.returncode == 3:
            raise ToolError(
                "HTML cannot be converted, because Chromium is not installed on this server.",
                "HTML_ENGINE_UNAVAILABLE",
            )
        if done.returncode != 0 or not result.is_file():
            raise ToolError("The page could not be printed.", "HTML_CONVERSION_FAILED")
        blocked = int(json.loads(done.stdout)["blocked"])
        with open_document(result) as pdf:
            count = len(pdf.pages)
        shutil.move(result, output)
    warnings = []
    if blocked:
        warnings.append(
            f"{blocked} file(s) that the page links to, such as images or styles, were not "
            "loaded. Only content inside the HTML file is used."
        )
    return {"pageCount": count, "blockedRequests": blocked, "warnings": warnings}
