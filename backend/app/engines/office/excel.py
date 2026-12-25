"""Writes the tables of an analyzed PDF as an Excel workbook."""

import re
from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.engines.office.layout import DocumentLayout, Paragraph, Table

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


def write_xlsx(layout: DocumentLayout, output_path: Path) -> int:
    """Write one sheet for each table. Returns their number, and writes nothing for 0."""
    runs = _collect_tables(layout)
    if not runs:
        return 0
    workbook = Workbook()
    workbook.remove(workbook.worksheets[0])
    for index, run in enumerate(runs, start=1):
        _write_table(workbook.create_sheet(f"Table {index} (page {run.page})"), run)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as file:
        workbook.save(file)
    return len(runs)
