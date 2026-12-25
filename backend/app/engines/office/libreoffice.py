"""Converts Office documents to PDF with LibreOffice, without macros and network access.

Every conversion gets its own user profile and folder. Macros and linked content are
switched off in the profile, and links to anything outside the document are removed from
the document before LibreOffice opens it. That is not possible for the old binary formats, and
newer versions of LibreOffice ask the address of a linked picture although links are switched
off. So all connections go to a proxy that does not exist, also where Linux does not allow an
empty network, as in most containers.
"""

import functools
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging import logger
from app.engines.external import run_program
from app.engines.office.package import (
    EXCEL,
    POWERPOINT,
    WORD,
    InvalidOfficeFile,
    OfficeFamily,
    inspect_office_file,
    prepare_workbook,
    sanitize_package,
)
from app.engines.pdf.document import ToolError, open_document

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
_PROXY = "/org.openoffice.Inet/Settings"
_NOWHERE = "http://127.0.0.1:9"
_PROFILE_SETTINGS = [
    (_PROXY, "ooInetProxyType", "2"),
    (_PROXY, "ooInetHTTPProxyName", "127.0.0.1"),
    (_PROXY, "ooInetHTTPProxyPort", "9"),
    (_PROXY, "ooInetHTTPSProxyName", "127.0.0.1"),
    (_PROXY, "ooInetHTTPSProxyPort", "9"),
    (_PROXY, "ooInetNoProxy", ""),
    (f"{_OFFICE}.Common/Security/Scripting", "MacroSecurityLevel", "3"),
    (f"{_OFFICE}.Common/Security/Scripting", "DisableMacrosExecution", "true"),
    (f"{_OFFICE}.Common/Security/Scripting", "BlockUntrustedRefererLinks", "true"),
    (f"{_OFFICE}.Writer/Content/Update", "Link", "0"),
    (f"{_OFFICE}.Calc/Content/Update", "Link", "2"),
    (f"{_OFFICE}.Calc/Formula/Load", "OOXMLRecalcMode", "1"),
    (f"{_OFFICE}.Calc/Formula/Load", "ODFRecalcMode", "1"),
]


def find_soffice() -> str | None:
    if settings.SOFFICE_PATH:
        return shutil.which(settings.SOFFICE_PATH)
    return shutil.which("soffice") or shutil.which("libreoffice")


@functools.cache
def without_network() -> tuple[str, ...]:
    """The start of a command that runs a program in an empty network, if Linux allows it."""
    unshare = shutil.which("unshare")
    if unshare is None:
        return ()
    prefix = (unshare, "--map-root-user", "--net", "--")
    try:
        works = subprocess.run([*prefix, "true"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        works = False
    if not works:
        logger.warning("This system does not allow programs to be started without a network")
    return prefix if works else ()


def _write_profile(profile: Path) -> None:
    items = "".join(
        f'<item oor:path="{path}"><prop oor:name="{name}" oor:op="fuse">'
        f"<value>{value}</value></prop></item>\n"
        for path, name, value in _PROFILE_SETTINGS
    )
    user = profile / "user"
    user.mkdir(parents=True)
    (user / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
        'xmlns:xs="http://www.w3.org/2001/XMLSchema" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
        f"{items}</oor:items>\n",
        encoding="utf-8",
    )


def _convert(folder: Path, source: Path, target_filter: str, extension: str) -> Path:
    soffice = find_soffice()
    if soffice is None:
        raise ToolError(
            "Office documents cannot be converted, because LibreOffice is not installed on "
            "this server.",
            "OFFICE_ENGINE_UNAVAILABLE",
        )
    profile = folder / "profile"
    if not profile.exists():
        _write_profile(profile)
    try:
        run_program(
            [
                *without_network(), soffice, f"-env:UserInstallation={profile.as_uri()}",
                "--headless", "--norestore", "--nologo", "--nodefault", "--nofirststartwizard",
                "--convert-to", f"{extension.lstrip('.')}:{target_filter}",
                "--outdir", str(folder / "out"), str(source),
            ],
            timeout=settings.PROCESSING_TIMEOUT_SECONDS,
            cwd=folder,
            # Nothing of the server's own environment, which holds its keys
            env={
                "PATH": os.environ.get("PATH", os.defpath), "HOME": str(folder),
                "TMPDIR": str(folder), "LANG": "C.UTF-8", "SAL_USE_VCLPLUGIN": "svp",
                "http_proxy": _NOWHERE, "https_proxy": _NOWHERE, "all_proxy": _NOWHERE,
            },
        )
    except subprocess.TimeoutExpired as err:
        raise ToolError("Converting the document took too long.", "PROCESSING_TIMEOUT") from err
    # LibreOffice reports success even if it cannot load a file, so check the result itself
    result = folder / "out" / f"{source.stem}{extension}"
    if not result.is_file() or result.stat().st_size == 0:
        raise InvalidOfficeFile(
            "The document could not be converted. It may be damaged or password-protected."
        )
    return result


def convert_to_pdf(
    source: Path, output: Path, parameters: dict[str, Any], family: OfficeFamily
) -> dict[str, Any]:
    warnings: list[str] = []
    is_legacy = inspect_office_file(source, family)
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        document = folder / f"document{family.extension}"
        if is_legacy:
            package = folder / f"source{family.legacy_extension}"
            shutil.copyfile(source, package)
            if family is EXCEL:
                # The print settings can only be applied to the newer format
                package = _convert(folder, package, "Calc MS Excel 2007 XML", EXCEL.extension)
            else:
                document = package
        else:
            package = source
        if document != package:

            def edit(parts: dict[str, bytes]) -> None:
                if family is EXCEL:
                    prepare_workbook(parts, parameters, warnings)

            removed = sanitize_package(package, document, edit)
            if removed:
                warnings.append(
                    f"{removed} linked item(s) from outside the document were not loaded."
                )
        pdf = _convert(folder, document, f"{_PDF_FILTERS[family.extension]}:{_PDF_OPTIONS}", ".pdf")
        with open_document(pdf) as result:
            count = len(result.pages)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(pdf, output)
    return {"pageCount": count, "warnings": warnings}
