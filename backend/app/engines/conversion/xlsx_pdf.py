"""Excel (XLSX/XLS) <-> PDF Conversion Adapters.

Implements:
1. ExcelToPdfConverter ('excel-to-pdf'):
   - Converts with isolated headless LibreOffice when it is installed, with sheet
     selection, fit-to-width and gridline options
   - Otherwise falls back to a text-only approximation, reported as a warning
2. PdfToExcelConverter ('pdf-to-excel'):
   - One worksheet per detected table; tables continued on the next page are joined
   - Numbers, percentages and currency amounts become numeric cells
   - Text outside tables goes to a separate worksheet, so nothing is dropped
"""

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.engines.conversion import libreoffice
from app.engines.conversion.base import (
    REDUCED_FIDELITY_WARNING,
    BaseConverter,
    ConversionResult,
    InputValidationError,
    require_single_source,
    run_cancellable,
)
from app.engines.conversion.office_input import EXCEL, inspect_office_file
from app.engines.conversion.pdf_extractor import escape_pdf_literal
from app.engines.conversion.pdf_layout import (
    DocumentLayout,
    Paragraph,
    Table,
    analyze_pdf,
)
from app.engines.conversion.validators import DocumentOutputValidator

XLSX_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
ET.register_namespace("x", XLSX_NS)


def escape_pdf_string(text: str) -> str:
    return escape_pdf_literal(text)


class ExcelToPdfConverter(BaseConverter):
    """Converts XLSX workbooks into printable ISO 32000-1 PDF reports."""

    @property
    def tool_id(self) -> str:
        return "excel-to-pdf"

    @property
    def source_formats(self) -> list[str]:
        return [".xlsx", ".xls"]

    @property
    def target_format(self) -> str:
        return ".pdf"

    @property
    def mime_type(self) -> str:
        return "application/pdf"

    def validate_input(self, source_path: Path) -> None:
        if inspect_office_file(source_path, EXCEL) and not libreoffice.is_available():
            raise InputValidationError(
                "Legacy .xls files are not supported on this server. Save the workbook as .xlsx."
            )

    async def convert(
        self,
        source_paths: list[Path],
        output_path: Path,
        parameters: dict[str, Any],
    ) -> ConversionResult:
        src = require_single_source(source_paths, self.tool_id)
        self.validate_input(src)

        warnings: list[str] = []
        if libreoffice.is_available():
            return await libreoffice.convert_office_to_pdf(
                source_paths, output_path, parameters, EXCEL, warnings
            )
        warnings.append(REDUCED_FIDELITY_WARNING)

        # Read shared strings if available
        shared_strings: list[str] = []
        with zipfile.ZipFile(src, "r") as zf:
            if "xl/sharedStrings.xml" in zf.namelist():
                ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in ss_root:
                    t_elem = next((c for c in si if c.tag.endswith("t")), None)
                    t_text = t_elem.text if (t_elem is not None and t_elem.text) else ""
                    shared_strings.append(t_text)

            # Read first worksheet
            sheet_files = [n for n in zf.namelist() if n.startswith("xl/worksheets/sheet")]
            if not sheet_files:
                raise InputValidationError("XLSX archive contains zero worksheets.")

            sheet_root = ET.fromstring(zf.read(sheet_files[0]))
            sheet_data = next((c for c in sheet_root if c.tag.endswith("sheetData")), None)

            table_rows: list[list[str]] = []
            if sheet_data is not None:
                for row_elem in sheet_data:
                    cells = [c for c in row_elem if c.tag.endswith("c")]
                    row_vals: list[str] = []
                    for c in cells:
                        cell_type = c.attrib.get("t", "n")
                        v_elem = next((child for child in c if child.tag.endswith("v")), None)
                        val = v_elem.text if (v_elem is not None and v_elem.text) else ""

                        if cell_type == "s" and val.isdigit():
                            idx = int(val)
                            val = shared_strings[idx] if idx < len(shared_strings) else val
                        elif cell_type == "inlineStr":
                            is_elem = next((child for child in c if child.tag.endswith("is")), None)
                            if is_elem is not None:
                                t_node = next(
                                    (child for child in is_elem if child.tag.endswith("t")), None
                                )
                                val = t_node.text if (t_node is not None and t_node.text) else ""

                        row_vals.append(val)
                    if any(row_vals):
                        table_rows.append(row_vals)

        if not table_rows:
            table_rows = [["(Empty Spreadsheet)"]]
            warnings.append("Spreadsheet contained zero data rows.")

        # Page layout: Landscape Letter (792 x 612 pt) for better tabular visibility
        page_w = 792.0
        page_h = 612.0
        margin_x = 40.0
        margin_top = 45.0
        row_height = 18.0
        max_rows_per_page = int((page_h - margin_top - 40.0) // row_height)

        # Chunk rows into pages
        pages_row_chunks = [
            table_rows[i : i + max_rows_per_page]
            for i in range(0, len(table_rows), max_rows_per_page)
        ]
        total_pages = len(pages_row_chunks)

        # Determine column count
        col_count = max(len(r) for r in table_rows)
        col_w = min(120.0, (page_w - (margin_x * 2)) / max(1, col_count))

        out = bytearray()
        out.extend(b"%PDF-1.7\n%\xff\xff\xff\xff\n")
        offsets: list[int] = []

        # 1: Catalog
        offsets.append(len(out))
        out.extend(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

        # 2: Pages root
        kids = " ".join(f"{3 + i * 2} 0 R" for i in range(total_pages))
        offsets.append(len(out))
        pages_obj = f"2 0 obj\n<< /Type /Pages /Count {total_pages} /Kids [ {kids} ] >>\nendobj\n"
        out.extend(pages_obj.encode("ascii"))

        for i, chunk in enumerate(pages_row_chunks):
            page_id = 3 + i * 2
            contents_id = 4 + i * 2

            offsets.append(len(out))
            res_dict = (
                "/Resources << /Font << "
                "/F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> "
                "/F2 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> "
                ">> >>"
            )
            page_obj = (
                f"{page_id} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 {page_w} {page_h} ] "
                f"{res_dict} /Contents {contents_id} 0 R >>\nendobj\n"
            ).encode("ascii")
            out.extend(page_obj)

            # Generate drawing and text stream
            stream_buf = io.BytesIO()
            y = page_h - margin_top

            # Draw table rows
            for r_idx, row in enumerate(chunk):
                is_header = (i == 0 and r_idx == 0)
                font_tag = "/F2 9" if is_header else "/F1 8"

                # Draw horizontal grid line
                x2 = margin_x + col_count * col_w
                stream_buf.write(
                    f"0.5 w 0.8 0.8 0.8 RG {margin_x:.2f} {y:.2f} m {x2:.2f} {y:.2f} l S\n".encode(
                        "ascii"
                    )
                )

                for c_idx, cell_str in enumerate(row):
                    cell_x = margin_x + (c_idx * col_w)
                    # Truncate to column bounds
                    display_text = cell_str[:18] if len(cell_str) > 18 else cell_str
                    escaped = escape_pdf_string(display_text)
                    text_y = y - 12.0
                    cmd = f"BT {font_tag} Tf {cell_x + 3:.2f} {text_y:.2f} Td ({escaped}) Tj ET\n"
                    stream_buf.write(cmd.encode("latin-1", errors="replace"))

                y -= row_height

            stream_bytes = stream_buf.getvalue()
            offsets.append(len(out))
            c_obj = (
                f"{contents_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n"
            ).encode("ascii") + stream_bytes + b"\nendstream\nendobj\n"
            out.extend(c_obj)

        # Info Object
        info_id = 3 + total_pages * 2
        offsets.append(len(out))
        escaped_title = escape_pdf_string(src.stem)
        info_obj = (
            f"{info_id} 0 obj\n"
            f"<< /Title ({escaped_title}) /Producer (Startup-PDF Excel Engine) >>\nendobj\n"
        ).encode("ascii")
        out.extend(info_obj)

        # XRef table
        xref_offset = len(out)
        total_objs = info_id + 1
        out.extend(f"xref\n0 {total_objs}\n0000000000 65535 f \n".encode("ascii"))
        for off in offsets:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        # Trailer
        trailer = (
            f"trailer\n<< /Size {total_objs} /Root 1 0 R /Info {info_id} 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
        out.extend(trailer)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(out)

        self.validate_output(output_path, {"expected_pages": total_pages})

        return ConversionResult(
            output_path=output_path,
            output_format="pdf",
            page_count=total_pages,
            warnings=warnings,
            metadata={
                "sourceSpreadsheet": src.name,
                "rowCount": len(table_rows),
                "colCount": col_count,
            },
            fidelity_capabilities=[
                "structured_tables",
                "gridline_rendering",
                "landscape_orientation",
                "cell_truncation_warning",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_pdf(
            output_path, expected_pages=expected.get("expected_pages")
        )


class PdfToExcelConverter(BaseConverter):
    """Extracts tabular data from PDF documents and exports to ECMA-376 XLSX spreadsheets."""

    @property
    def tool_id(self) -> str:
        return "pdf-to-excel"

    @property
    def source_formats(self) -> list[str]:
        return [".pdf"]

    @property
    def target_format(self) -> str:
        return ".xlsx"

    @property
    def mime_type(self) -> str:
        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    def validate_input(self, source_path: Path) -> None:
        if not source_path.is_file():
            raise InputValidationError(f"Input file not found: {source_path}")
        DocumentOutputValidator.validate_pdf(source_path)

    async def convert(
        self,
        source_paths: list[Path],
        output_path: Path,
        parameters: dict[str, Any],
    ) -> ConversionResult:
        src = require_single_source(source_paths, self.tool_id)
        self.validate_input(src)

        layout = await run_cancellable(lambda stop: analyze_pdf(src, stop, mode="tables"))
        table_count = await run_cancellable(lambda _: _write_xlsx(layout, output_path))
        self.validate_output(output_path, {})

        warnings = list(layout.warnings)
        if table_count == 0:
            warnings.append(
                "no_tables_detected: No table was found, so the text was placed line by line."
            )
        return ConversionResult(
            output_path=output_path,
            output_format="xlsx",
            page_count=len(layout.pages),
            warnings=warnings,
            metadata={"tableCount": table_count},
            fidelity_capabilities=[
                "table_detection",
                "merged_cells",
                "numeric_type_inference",
                "ocr_status_reporting",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_xlsx(output_path)


_THIN = Side(style="thin", color="999999")
_GRID = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_NUMBER_RE = re.compile(
    r"(?P<open>\()?(?P<sign>[-\u2212+])?\s?(?P<currency>[$\u20ac\u00a3\u00a5\u20b9])?\s?"
    r"(?P<sign2>[-\u2212])?(?P<digits>\d{1,3}(?:,\d{3})+|\d+)(?P<fraction>\.\d+)?"
    r"\s?(?P<percent>%)?(?P<close>\))?"
)


def parse_number(text: str) -> tuple[int | float, str] | None:
    """Return (value, number format) for text that is unambiguously a number, else None.

    Codes with leading zeros and numbers beyond Excel's 15-digit precision stay text.
    """
    match = _NUMBER_RE.fullmatch(text.strip())
    if match is None or bool(match["open"]) != bool(match["close"]):
        return None
    digits = match["digits"].replace(",", "")
    fraction = match["fraction"] or ""
    if (len(digits) > 1 and digits[0] == "0") or len(digits) + len(fraction) > 16:
        return None
    value: int | float = float(digits + fraction) if fraction else int(digits)
    negative = match["open"] or match["sign"] in ("-", "\u2212") or match["sign2"]
    if negative:
        value = -value
    decimals = max(0, len(fraction) - 1)
    number_format = "#,##0" if "," in match["digits"] else "0"
    if decimals:
        number_format += "." + "0" * decimals
    if match["percent"]:
        return round(value / 100, decimals + 2), number_format + "%"
    if match["currency"]:
        number_format = f'"{match["currency"]}"{number_format}'
    if match["open"]:
        number_format = f"{number_format};({number_format})"
    if number_format == "0" or (not match["currency"] and number_format.strip("0.") == ""):
        number_format = "General" if not decimals else number_format
    return value, number_format


def _set_cell(sheet: Worksheet, row: int, column: int, text: str) -> None:
    cell = sheet.cell(row=row, column=column)
    number = parse_number(text)
    if number is not None:
        cell.value, cell.number_format = number
        return
    cell.value = text[:32767]
    # Text from a PDF must never become a live formula.
    cell.data_type = "s"
    if "\n" in text:
        cell.alignment = Alignment(wrap_text=True, vertical="top")


@dataclass
class _TableRun:
    """A table together with its continuations on the following pages."""

    page: int
    parts: list[Table]


def _row_texts(table: Table, row: int) -> list[tuple[int, str]]:
    return sorted((cell.col, cell.text) for cell in table.cells if cell.row == row)


def _continues(previous: Table, table: Table) -> bool:
    return (
        previous.ruled == table.ruled
        and len(previous.col_widths) == len(table.col_widths)
        and abs(previous.x0 - table.x0) < 15
        and all(
            abs(a - b) < 15 for a, b in zip(previous.col_widths, table.col_widths, strict=True)
        )
    )


def _collect_tables(layout: DocumentLayout) -> list[_TableRun]:
    runs: list[_TableRun] = []
    open_run: _TableRun | None = None
    for page in layout.pages:
        for index, block in enumerate(page.blocks):
            if not isinstance(block, Table):
                # A header, footer or page number may separate the parts of one table.
                if isinstance(block, Paragraph) and not (
                    block.bottom < 0.12 * page.height or block.top > 0.88 * page.height
                ):
                    open_run = None
                continue
            first = not any(isinstance(b, Table) for b in page.blocks[:index])
            if (
                open_run is not None
                and first
                and open_run.page + len(open_run.parts) == page.number
                and _continues(open_run.parts[-1], block)
            ):
                open_run.parts.append(block)
            else:
                open_run = _TableRun(page.number, [block])
                runs.append(open_run)
    return runs


def _write_table(sheet: Worksheet, run: _TableRun) -> None:
    offset = 0
    header = _row_texts(run.parts[0], 0)
    for index, table in enumerate(run.parts):
        skip = 1 if index and _row_texts(table, 0) == header else 0
        for item in table.cells:
            if item.row < skip:
                continue
            row, column = offset + item.row - skip + 1, item.col + 1
            _set_cell(sheet, row, column, item.text)
            cell = sheet.cell(row=row, column=column)
            if item.lines and all(w.style.bold for line in item.lines for w in line.words):
                cell.font = Font(bold=True)
            if table.ruled:
                for r in range(row, row + item.row_span):
                    for c in range(column, column + item.col_span):
                        sheet.cell(row=r, column=c).border = _GRID
            if item.row_span > 1 or item.col_span > 1:
                sheet.merge_cells(
                    start_row=row,
                    start_column=column,
                    end_row=row + item.row_span - 1,
                    end_column=column + item.col_span - 1,
                )
        offset += table.row_count - skip
    for index, width in enumerate(run.parts[0].col_widths):
        letter = get_column_letter(index + 1)
        sheet.column_dimensions[letter].width = min(80.0, max(6.0, width / 5.4))


def _write_xlsx(layout: DocumentLayout, output_path: Path) -> int:
    workbook = Workbook()
    default = workbook.active
    assert isinstance(default, Worksheet)
    runs = _collect_tables(layout)
    for index, run in enumerate(runs, start=1):
        sheet = workbook.create_sheet(f"Table {index} (page {run.page})")
        _write_table(sheet, run)

    texts = [
        (page.number, block.text)
        for page in layout.pages
        for block in page.blocks
        if isinstance(block, Paragraph)
    ]
    if texts or not runs:
        sheet = workbook.create_sheet("Other text" if runs else "Text")
        sheet.append(["Page", "Text"])
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for row, (number, text) in enumerate(texts, start=2):
            sheet.cell(row=row, column=1, value=number)
            # Text such as "a | b | c" carries its own column separators.
            parts = [part.strip() for part in re.split(r"\t|\s\|\s", text)]
            for column, part in enumerate(parts, start=2):
                _set_cell(sheet, row, column, part)
        sheet.column_dimensions["B"].width = 100 if runs else 60
    workbook.remove(default)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
    return len(runs)
