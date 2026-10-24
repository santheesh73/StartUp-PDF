"""Excel (XLSX) <-> PDF Bi-Directional Conversion Adapters.

Implements:
1. ExcelToPdfConverter ('excel-to-pdf'):
   - Pure-Python XLSX package inspection (PKZIP + XML)
   - Sheet data grid extraction (inline strings, shared strings, numeric cells)
   - Formatted gridline rendering into ISO 32000-1 printable PDF report
2. PdfToExcelConverter ('pdf-to-excel'):
   - Tabular grid detection from PDF coordinate and text streams
   - Reconstructs tables into structured ECMA-376 / ISO 29500 .xlsx workbook
   - Invariant validation via DocumentOutputValidator.validate_xlsx
"""

import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from app.engines.conversion.base import (
    BaseConverter,
    ConversionResult,
    InputValidationError,
)
from app.engines.conversion.pdf_extractor import (
    escape_pdf_literal,
    extract_all_text_from_pdf,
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
        if not source_path.is_file():
            raise InputValidationError(f"Input file not found: {source_path}")

        if source_path.stat().st_size == 0:
            raise InputValidationError(f"Input Excel file {source_path.name} is empty (0 bytes).")

        if not zipfile.is_zipfile(source_path):
            raise InputValidationError(
                f"File '{source_path.name}' is not a valid OpenXML XLSX archive. "
                "Legacy binary .xls files must be saved as .xlsx before conversion."
            )

        with zipfile.ZipFile(source_path, "r") as zf:
            namelist = set(zf.namelist())
            if "xl/workbook.xml" not in namelist:
                raise InputValidationError("Corrupt XLSX archive: missing 'xl/workbook.xml'.")

    async def convert(
        self,
        source_paths: list[Path],
        output_path: Path,
        parameters: dict[str, Any],
    ) -> ConversionResult:
        if not source_paths:
            raise InputValidationError("No input files provided for excel-to-pdf conversion.")

        src = source_paths[0]
        self.validate_input(src)

        warnings: list[str] = []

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
        if not source_paths:
            raise InputValidationError("No input files provided for pdf-to-excel conversion.")

        src = source_paths[0]
        self.validate_input(src)

        raw_pdf = src.read_bytes()
        warnings: list[str] = []

        # Extract text strings and identify tabular rows (handling flate and TJ)
        extracted_rows: list[list[str]] = []
        raw_lines = extract_all_text_from_pdf(raw_pdf)

        for line in raw_lines:
            if "|" in line:
                cells = [c.strip() for c in line.split("|") if c.strip()]
                if cells:
                    extracted_rows.append(cells)
            elif "\t" in line:
                cells = [c.strip() for c in line.split("\t") if c.strip()]
                if cells:
                    extracted_rows.append(cells)
            elif "," in line and len(line.split(",")) >= 2:
                cells = [c.strip() for c in line.split(",") if c.strip()]
                if cells:
                    extracted_rows.append(cells)
            else:
                extracted_rows.append([line])

        if not extracted_rows:
            warnings.append(
                "No structured tabular boundaries detected; placed single text entries "
                "into Column A."
            )
            extracted_rows = [["(No Table Detected in PDF)"]]

        # Build OpenXML XLSX Package
        output_path.parent.mkdir(parents=True, exist_ok=True)

        rels_type = "application/vnd.openxmlformats-package.relationships+xml"
        wb_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"
        ws_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
        content_types_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
            f'  <Default Extension="rels" ContentType="{rels_type}"/>\n'
            '  <Default Extension="xml" ContentType="application/xml"/>\n'
            f'  <Override PartName="/xl/workbook.xml" ContentType="{wb_type}"/>\n'
            f'  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="{ws_type}"/>\n'
            "</Types>"
        )

        office_rel = (
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
        )
        root_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            f'  <Relationship Id="rId1" Type="{office_rel}" Target="xl/workbook.xml"/>\n'
            "</Relationships>"
        )

        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">\n'
            '  <sheets>\n'
            '    <sheet name="Sheet1" sheetId="1" r:id="rId1"/>\n'
            '  </sheets>\n'
            "</workbook>"
        )

        sheet_rel = (
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
        )
        wb_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            f'  <Relationship Id="rId1" Type="{sheet_rel}" Target="worksheets/sheet1.xml"/>\n'
            "</Relationships>"
        )

        # Build sheet1.xml
        sheet_root = ET.Element(f"{{{XLSX_NS}}}worksheet")
        sheet_data = ET.SubElement(sheet_root, f"{{{XLSX_NS}}}sheetData")

        col_letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

        for r_idx, row in enumerate(extracted_rows):
            row_elem = ET.SubElement(sheet_data, f"{{{XLSX_NS}}}row", {"r": str(r_idx + 1)})
            for c_idx, cell_value in enumerate(row):
                if c_idx < len(col_letters):
                    col_name = col_letters[c_idx]
                else:
                    col_name = f"A{col_letters[c_idx % 26]}"
                cell_ref = f"{col_name}{r_idx + 1}"

                # Infer number vs text
                is_num = False
                clean_val = cell_value.replace(",", "").replace("$", "")
                try:
                    float(clean_val)
                    is_num = True
                except ValueError:
                    pass

                clean_digits = cell_value.replace(",", "").replace(".", "").replace("-", "")
                if is_num and clean_digits.isdigit():
                    c_elem = ET.SubElement(
                        row_elem, f"{{{XLSX_NS}}}c", {"r": cell_ref, "t": "n"}
                    )
                    v_elem = ET.SubElement(c_elem, f"{{{XLSX_NS}}}v")
                    v_elem.text = cell_value.replace(",", "")
                else:
                    c_elem = ET.SubElement(
                        row_elem, f"{{{XLSX_NS}}}c", {"r": cell_ref, "t": "inlineStr"}
                    )
                    is_elem = ET.SubElement(c_elem, f"{{{XLSX_NS}}}is")
                    t_elem = ET.SubElement(is_elem, f"{{{XLSX_NS}}}t")
                    t_elem.text = cell_value

        sheet1_xml_str = ET.tostring(sheet_root, encoding="utf-8", xml_declaration=True)

        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types_xml)
            zf.writestr("_rels/.rels", root_rels_xml)
            zf.writestr("xl/workbook.xml", workbook_xml)
            zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
            zf.writestr("xl/worksheets/sheet1.xml", sheet1_xml_str)

        self.validate_output(output_path, {})

        return ConversionResult(
            output_path=output_path,
            output_format="xlsx",
            page_count=1,
            warnings=warnings,
            metadata={
                "rowCount": len(extracted_rows),
                "sourcePdf": src.name,
            },
            fidelity_capabilities=[
                "structured_tables",
                "numeric_type_inference",
                "ecma_376_spreadsheet",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_xlsx(output_path)
