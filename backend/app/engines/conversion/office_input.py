"""Inspection and sanitization of untrusted Office documents.

Runs before a document reaches LibreOffice:
- identifies the real container (OpenXML zip or legacy OLE2) from its content,
  because uploads are stored without their original extension
- refuses VBA macros, password-protected files and zip bombs
- removes every external reference (linked images, templates, workbooks), so a
  document cannot make the server read local files or contact other hosts
"""

import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lxml import etree

from app.engines.conversion.base import InputValidationError, SecurityViolationError

OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
MAX_UNCOMPRESSED_BYTES = 400 * 1024 * 1024
MAX_PACKAGE_ENTRIES = 20_000

HYPERLINK_REL = "/hyperlink"
ALT_CHUNK_REL = "/aFChunk"
SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


@dataclass(frozen=True)
class OfficeFamily:
    """Format-specific facts for one Office application."""

    label: str
    extension: str
    legacy_extension: str
    main_part: re.Pattern[str]
    legacy_streams: tuple[str, ...]


WORD = OfficeFamily(
    "Word", ".docx", ".doc", re.compile(r"word/document\d*\.xml"), ("WordDocument",)
)
POWERPOINT = OfficeFamily(
    "PowerPoint",
    ".pptx",
    ".ppt",
    re.compile(r"ppt/presentation\d*\.xml"),
    ("PowerPoint Document",),
)
EXCEL = OfficeFamily(
    "Excel", ".xlsx", ".xls", re.compile(r"xl/workbook\d*\.xml"), ("Workbook", "Book")
)


def parse_xml(data: bytes) -> Any:
    """Parse untrusted XML without entity expansion, DTD loading or network access."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        return etree.fromstring(data, parser)
    except etree.XMLSyntaxError as err:
        raise InputValidationError(f"Corrupt XML inside the Office document: {err.msg}") from err


def _has_ole_entry(raw: bytes, name: str) -> bool:
    """Return True if an OLE2 directory entry with exactly this name exists."""
    encoded = name.encode("utf-16-le") + b"\x00\x00"
    pos = raw.find(encoded)
    while pos != -1:
        # Directory entries are 128-byte records; offset 64 holds the name length in bytes.
        if pos % 128 == 0 and raw[pos + 64 : pos + 66] == len(encoded).to_bytes(2, "little"):
            return True
        pos = raw.find(encoded, pos + 2)
    return False


def _refuse_macros(family: OfficeFamily) -> SecurityViolationError:
    return SecurityViolationError(
        f"Security Violation: Embedded VBA macros detected in {family.label} document. "
        "Macro execution is prohibited under Startup-PDF security contracts."
    )


def inspect_office_file(path: Path, family: OfficeFamily) -> bool:
    """Validate an uploaded Office file. Returns True for a legacy binary document."""
    if not path.is_file():
        raise InputValidationError("Input file not found.")
    if path.stat().st_size == 0:
        raise InputValidationError(f"The {family.label} document is empty (0 bytes).")

    if zipfile.is_zipfile(path):
        _inspect_package(path, family)
        return False

    raw = path.read_bytes()
    if raw.startswith(OLE_MAGIC):
        if _has_ole_entry(raw, "EncryptedPackage"):
            raise InputValidationError(
                f"This {family.label} document is password-protected. "
                "Remove the password and upload it again."
            )
        if not any(_has_ole_entry(raw, name) for name in family.legacy_streams):
            raise InputValidationError(
                f"The file is not a {family.label} document "
                f"({family.extension} or {family.legacy_extension})."
            )
        if any(_has_ole_entry(raw, name) for name in ("_VBA_PROJECT", "_VBA_PROJECT_CUR")):
            raise _refuse_macros(family)
        return True

    raise InputValidationError(
        f"The file is not a valid {family.label} document "
        f"({family.extension} or {family.legacy_extension})."
    )


def _inspect_package(path: Path, family: OfficeFamily) -> None:
    try:
        with zipfile.ZipFile(path) as package:
            entries = package.infolist()
            content_types = (
                package.read("[Content_Types].xml")
                if "[Content_Types].xml" in package.namelist()
                else b""
            )
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as err:
        raise InputValidationError(f"Corrupt {family.label} archive.") from err

    names = [entry.filename for entry in entries]
    if len(entries) > MAX_PACKAGE_ENTRIES or len(set(names)) != len(names):
        raise SecurityViolationError("Security Violation: Malformed Office archive.")
    if sum(entry.file_size for entry in entries) > MAX_UNCOMPRESSED_BYTES:
        raise SecurityViolationError(
            "Security Violation: The document expands beyond the permitted size."
        )
    if not any(family.main_part.fullmatch(name) for name in names):
        raise InputValidationError(
            f"The file is not a valid {family.label} document ({family.extension})."
        )
    if (
        any(name.lower().endswith(("vbaproject.bin", "vbadata.xml")) for name in names)
        or b"vbaProject" in content_types
        or b"macroEnabled" in content_types
    ):
        raise _refuse_macros(family)


def _strip_external_relationships(data: bytes) -> tuple[bytes, int]:
    """Drop relationships that point outside the package; hyperlinks are kept."""
    root = parse_xml(data)
    removed = 0
    for rel in list(root):
        if not isinstance(rel.tag, str):
            continue
        rel_type = rel.get("Type", "")
        if rel_type.endswith(HYPERLINK_REL):
            continue
        target = rel.get("Target", "")
        outside = re.match(r"[A-Za-z][A-Za-z0-9+.-]*:|//|\\\\", target) is not None
        if (
            rel.get("TargetMode", "").lower() == "external"
            or outside
            or rel_type.endswith(ALT_CHUNK_REL)
        ):
            root.remove(rel)
            removed += 1
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True), removed


def _svg_has_external_reference(data: bytes) -> bool:
    text = data.decode("utf-8", errors="ignore")
    if "<!ENTITY" in text or "@import" in text:
        return True
    references = re.findall(r"""(?:href\s*=\s*["']|url\(\s*["']?)\s*([^"')\s]+)""", text)
    return any(not ref.startswith(("#", "data:")) for ref in references)


def sanitize_package(
    source: Path,
    target: Path,
    edit_parts: Callable[[dict[str, bytes]], None] | None = None,
) -> int:
    """Copy an OpenXML package without external references.

    ``edit_parts`` may modify the XML parts in place before they are written.
    Returns the number of external references removed.
    """
    removed = 0
    with (
        zipfile.ZipFile(source) as src,
        zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as dst,
    ):
        parts: dict[str, bytes] = {}
        try:
            for entry in src.infolist():
                data = src.read(entry)
                name = entry.filename.lower()
                if name.endswith(".rels"):
                    data, count = _strip_external_relationships(data)
                    removed += count
                elif name.endswith(".svg") and _svg_has_external_reference(data):
                    data = b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>'
                    removed += 1
                parts[entry.filename] = data
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError) as err:
            raise InputValidationError("Corrupt Office archive.") from err
        if edit_parts is not None:
            edit_parts(parts)
        for name, data in parts.items():
            dst.writestr(name, data)
    return removed


# --------------------------------------------------------------------------------------
# Excel print setup
# --------------------------------------------------------------------------------------

# Elements that must come after each inserted element (CT_Worksheet sequence).
_AFTER_PAGE_SETUP = (
    "headerFooter rowBreaks colBreaks customProperties cellWatches ignoredErrors smartTags "
    "drawing legacyDrawing legacyDrawingHF drawingHF picture oleObjects controls "
    "webPublishItems tableParts extLst"
).split()
_AFTER_PRINT_OPTIONS = ["pageMargins", "pageSetup", *_AFTER_PAGE_SETUP]

# Usable width of a page in points, and the smallest scale that is still readable.
_PORTRAIT_WIDTH = 510.0
_LANDSCAPE_WIDTH = 740.0
_MIN_READABLE_SCALE = 0.4
_POINTS_PER_CHARACTER = 5.4


def _tag(name: str) -> str:
    return f"{{{SHEET_NS}}}{name}"


def _get_or_insert(root: Any, name: str, successors: list[str]) -> Any:
    element = root.find(_tag(name))
    if element is None:
        element = etree.Element(_tag(name))
        following = {_tag(s) for s in successors}
        anchor = next((child for child in root if child.tag in following), None)
        if anchor is None:
            root.append(element)
        else:
            anchor.addprevious(element)
    return element


def _column_number(reference: str) -> int:
    number = 0
    for char in reference:
        if not char.isalpha():
            break
        number = number * 26 + ord(char.upper()) - 64
    return number


def _sheet_width_points(root: Any) -> float:
    last_column = 0
    for row in root.iterfind(f"{_tag('sheetData')}/{_tag('row')}"):
        if len(row):
            last_column = max(last_column, _column_number(row[-1].get("r", "")) or len(row))
    format_pr = root.find(_tag("sheetFormatPr"))
    default = float(format_pr.get("defaultColWidth", 9.14)) if format_pr is not None else 9.14
    width = last_column * default
    for col in root.iterfind(f"{_tag('cols')}/{_tag('col')}"):
        first, last = int(col.get("min", 1)), min(int(col.get("max", 1)), last_column)
        if last >= first:
            actual = 0.0 if col.get("hidden") in ("1", "true") else float(col.get("width", default))
            width += (last - first + 1) * (actual - default)
    return width * _POINTS_PER_CHARACTER


def _fit_sheet_to_page_width(root: Any) -> bool:
    """Scale a sheet to one page wide unless its author set the scaling. False if too wide."""
    sheet_pr = root.find(_tag("sheetPr"))
    page_pr = sheet_pr.find(_tag("pageSetUpPr")) if sheet_pr is not None else None
    setup = root.find(_tag("pageSetup"))
    if (
        (page_pr is not None and page_pr.get("fitToPage") in ("1", "true"))
        or (setup is not None and setup.get("scale") not in (None, "100"))
        or root.find(_tag("colBreaks")) is not None
    ):
        return True

    width = _sheet_width_points(root)
    if width > _LANDSCAPE_WIDTH / _MIN_READABLE_SCALE:
        return False

    if sheet_pr is None:
        sheet_pr = etree.Element(_tag("sheetPr"))
        root.insert(0, sheet_pr)
    if page_pr is None:
        page_pr = etree.SubElement(sheet_pr, _tag("pageSetUpPr"))
    page_pr.set("fitToPage", "1")

    setup = _get_or_insert(root, "pageSetup", _AFTER_PAGE_SETUP)
    setup.attrib.pop("scale", None)
    setup.set("fitToWidth", "1")
    setup.set("fitToHeight", "0")
    if setup.get("orientation") in (None, "default") and width > _PORTRAIT_WIDTH:
        setup.set("orientation", "landscape")
    return True


def prepare_workbook(
    parts: dict[str, bytes], parameters: dict[str, Any], warnings: list[str]
) -> None:
    """Apply the excel-to-pdf options to the workbook's XML parts.

    Options: ``sheets`` (names or 1-based positions), ``fitColumnsToPage`` (default True)
    and ``showGridlines`` (default False).
    """
    workbook_name = next((n for n in parts if EXCEL.main_part.fullmatch(n)), None)
    if workbook_name is None:
        raise InputValidationError("Corrupt Excel archive: the workbook part is missing.")
    folder, _, base = workbook_name.rpartition("/")
    workbook = parse_xml(parts[workbook_name])
    rels_data = parts.get(f"{folder}/_rels/{base}.rels")
    targets = (
        {rel.get("Id"): rel.get("Target", "") for rel in parse_xml(rels_data)} if rels_data else {}
    )
    sheets = list(workbook.iterfind(f"{_tag('sheets')}/{_tag('sheet')}"))

    selection = parameters.get("sheets")
    if selection:
        if not isinstance(selection, list):
            raise InputValidationError("'sheets' must be a list of sheet names or positions.")
        names = [sheet.get("name") for sheet in sheets]
        wanted: set[int] = set()
        for item in selection:
            if isinstance(item, int) and not isinstance(item, bool) and 1 <= item <= len(sheets):
                wanted.add(item - 1)
            elif item in names:
                wanted.add(names.index(item))
            else:
                # Sheet names are document content, so they stay out of logged messages.
                raise InputValidationError(
                    f"A requested sheet does not exist. The workbook has {len(sheets)} sheet(s)."
                )
        for index, sheet in enumerate(sheets):
            if index in wanted:
                sheet.attrib.pop("state", None)
            else:
                sheet.set("state", "hidden")
        for view in workbook.iterfind(f"{_tag('bookViews')}/{_tag('workbookView')}"):
            view.set("activeTab", str(min(wanted)))
            view.set("firstSheet", str(min(wanted)))
        parts[workbook_name] = etree.tostring(
            workbook, xml_declaration=True, encoding="UTF-8", standalone=True
        )

    fit_columns = parameters.get("fitColumnsToPage", True) is not False
    gridlines = parameters.get("showGridlines", False) is True
    if not fit_columns and not gridlines:
        return
    for sheet in sheets:
        target = targets.get(sheet.get(REL_ID), "")
        part_name = target.lstrip("/") if target.startswith("/") else f"{folder}/{target}"
        if sheet.get("state") in ("hidden", "veryHidden") or part_name not in parts:
            continue
        root = parse_xml(parts[part_name])
        if root.tag != _tag("worksheet"):
            continue
        if fit_columns and not _fit_sheet_to_page_width(root):
            warnings.append(
                f"wide_sheet: Sheet '{sheet.get('name')}' is too wide to stay readable on one "
                "page, so its columns continue on additional pages."
            )
        if gridlines:
            _get_or_insert(root, "printOptions", _AFTER_PRINT_OPTIONS).set("gridLines", "1")
        parts[part_name] = etree.tostring(
            root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
