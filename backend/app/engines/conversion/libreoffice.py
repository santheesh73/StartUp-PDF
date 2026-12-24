"""Isolated headless LibreOffice runner for Office-to-PDF conversion.

Every conversion gets its own process, user profile and temporary directory. Macros and
linked content are disabled in the profile, the process sees none of the server's
environment variables, and it runs without network access where the kernel allows it.
"""

import asyncio
import functools
import json
import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium

from app.core.config import settings
from app.core.logging import logger
from app.engines.conversion.base import (
    ConversionError,
    ConversionResult,
    InputValidationError,
)
from app.engines.conversion.office_input import (
    EXCEL,
    POWERPOINT,
    WORD,
    OfficeFamily,
    inspect_office_file,
    prepare_workbook,
    sanitize_package,
)
from app.engines.conversion.pdf_layout import PDFIUM_LOCK
from app.engines.conversion.validators import DocumentOutputValidator

_PDF_FILTERS = {
    WORD.extension: "writer_pdf_Export",
    POWERPOINT.extension: "impress_pdf_Export",
    EXCEL.extension: "calc_pdf_Export",
}
_PDF_OPTIONS = json.dumps(
    {
        "UseTaggedPDF": {"type": "boolean", "value": "true"},
        "ExportBookmarks": {"type": "boolean", "value": "true"},
    }
)

_OFFICE = "/org.openoffice.Office"
_PROFILE_SETTINGS = [
    (f"{_OFFICE}.Common/Security/Scripting", "MacroSecurityLevel", "3"),
    (f"{_OFFICE}.Common/Security/Scripting", "DisableMacrosExecution", "true"),
    (f"{_OFFICE}.Common/Security/Scripting", "BlockUntrustedRefererLinks", "true"),
    (f"{_OFFICE}.Writer/Content/Update", "Link", "0"),
    (f"{_OFFICE}.Calc/Content/Update", "Link", "2"),
    (f"{_OFFICE}.Calc/Formula/Load", "OOXMLRecalcMode", "1"),
    (f"{_OFFICE}.Calc/Formula/Load", "ODFRecalcMode", "1"),
]


def find_soffice() -> str | None:
    """Locate the LibreOffice executable, or return None if it is not installed."""
    if settings.SOFFICE_PATH:
        return shutil.which(settings.SOFFICE_PATH)
    return shutil.which("soffice") or shutil.which("libreoffice")


def is_available() -> bool:
    return find_soffice() is not None


@functools.lru_cache(maxsize=1)
def _network_isolation() -> tuple[str, ...]:
    """Command prefix that runs a process in an empty network namespace, if permitted."""
    unshare = shutil.which("unshare")
    if unshare is None:
        return ()
    prefix = (unshare, "--map-root-user", "--net", "--")
    try:
        probe = subprocess.run([*prefix, "true"], capture_output=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return ()
    return prefix if probe.returncode == 0 else ()


def _write_profile(profile: Path) -> None:
    items = "".join(
        f'<item oor:path="{path}"><prop oor:name="{name}" oor:op="fuse">'
        f"<value>{value}</value></prop></item>\n"
        for path, name, value in _PROFILE_SETTINGS
    )
    user_dir = profile / "user"
    user_dir.mkdir(parents=True)
    (user_dir / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
        'xmlns:xs="http://www.w3.org/2001/XMLSchema" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
        f"{items}</oor:items>\n",
        encoding="utf-8",
    )


async def _run_soffice(work_dir: Path, source: Path, target_filter: str, extension: str) -> Path:
    """Convert ``source`` and return the produced file."""
    soffice = find_soffice()
    if soffice is None:
        raise ConversionError("The Office conversion engine is not installed on this server.")

    profile = work_dir / "profile"
    if not profile.exists():
        _write_profile(profile)
    out_dir = work_dir / "out"
    process = await asyncio.create_subprocess_exec(
        *_network_isolation(),
        soffice,
        f"-env:UserInstallation={profile.as_uri()}",
        "--headless",
        "--norestore",
        "--nologo",
        "--nodefault",
        "--nofirststartwizard",
        "--convert-to",
        f"{extension.lstrip('.')}:{target_filter}",
        "--outdir",
        str(out_dir),
        str(source),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
        cwd=work_dir,
        env={
            "PATH": os.environ.get("PATH", os.defpath),
            "HOME": str(work_dir),
            "TMPDIR": str(work_dir),
            "LANG": "C.UTF-8",
            "SAL_USE_VCLPLUGIN": "svp",
        },
        start_new_session=True,
    )
    try:
        # The job service bounds the total time; cancellation lands here.
        return_code = await process.wait()
    finally:
        if process.returncode is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()

    # LibreOffice exits with 0 even when it cannot load a file, so check the result itself.
    result = out_dir / f"{source.stem}{extension}"
    if not result.is_file() or result.stat().st_size == 0:
        logger.warning("LibreOffice produced no output (exit code %s)", return_code)
        raise ConversionError(
            "The document could not be converted. It may be damaged or password-protected."
        )
    return result


def _count_pages(pdf_path: Path) -> int:
    with PDFIUM_LOCK:
        document = pdfium.PdfDocument(pdf_path)
        try:
            return len(document)
        finally:
            document.close()


async def convert_office_to_pdf(
    source_paths: list[Path],
    output_path: Path,
    parameters: dict[str, Any],
    family: OfficeFamily,
    warnings: list[str],
) -> ConversionResult:
    """Convert one Word, PowerPoint or Excel document to PDF with LibreOffice."""
    source = source_paths[0]
    is_legacy = inspect_office_file(source, family)

    with tempfile.TemporaryDirectory(prefix="startup-pdf-office-") as temp:
        work_dir = Path(temp)
        if is_legacy:
            package = work_dir / f"source{family.legacy_extension}"
            shutil.copyfile(source, package)
            if family is EXCEL:
                # Print setup is applied to OpenXML, so bring old workbooks into that format.
                package = await _run_soffice(
                    work_dir, package, "Calc MS Excel 2007 XML", EXCEL.extension
                )
        else:
            package = source

        document = package
        if not is_legacy or family is EXCEL:
            document = work_dir / f"document{family.extension}"

            def edit_parts(parts: dict[str, bytes]) -> None:
                if family is EXCEL:
                    prepare_workbook(parts, parameters, warnings)

            removed = await asyncio.to_thread(sanitize_package, package, document, edit_parts)
            if removed:
                warnings.append(
                    f"external_content_removed: {removed} linked item(s) stored outside the "
                    "document were not loaded, for security."
                )

        filter_name = f"{_PDF_FILTERS[family.extension]}:{_PDF_OPTIONS}"
        pdf = await _run_soffice(work_dir, document, filter_name, ".pdf")
        page_count = await asyncio.to_thread(_count_pages, pdf)
        if page_count > settings.MAX_PAGES_PER_JOB:
            raise InputValidationError(
                f"The converted document has {page_count} pages; "
                f"the limit is {settings.MAX_PAGES_PER_JOB}."
            )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(pdf, output_path)

    DocumentOutputValidator.validate_pdf(output_path)
    return ConversionResult(
        output_path=output_path,
        output_format="pdf",
        page_count=page_count,
        warnings=warnings,
        metadata={"engine": "libreoffice"},
        fidelity_capabilities=[
            "layout_preservation",
            "embedded_fonts",
            "images_and_charts",
            "tagged_pdf",
        ],
    )
