"""Word (DOCX/DOC) <-> PDF Conversion Adapters.

Implements:
1. WordToPdfConverter ('word-to-pdf'):
   - Converts with isolated headless LibreOffice when it is installed
   - Otherwise falls back to a text-only approximation, reported as a warning
   - Macro security guard: strictly refuses documents with embedded VBA
2. PdfToWordConverter ('pdf-to-word'):
   - Rebuilds paragraphs, headings, lists, tables and figures as an editable .docx
   - Warns when OCR is required for scanned image-only documents
"""

import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from docx.text.paragraph import Paragraph as DocxParagraph

from app.engines.conversion import libreoffice
from app.engines.conversion.base import (
    REDUCED_FIDELITY_WARNING,
    BaseConverter,
    ConversionResult,
    InputValidationError,
    require_single_source,
    run_cancellable,
)
from app.engines.conversion.office_input import WORD, inspect_office_file
from app.engines.conversion.pdf_extractor import escape_pdf_literal
from app.engines.conversion.pdf_layout import (
    DocumentLayout,
    Figure,
    PageLayout,
    Paragraph,
    Run,
    Table,
    analyze_pdf,
)
from app.engines.conversion.validators import DocumentOutputValidator

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ET.register_namespace("w", W_NS)
ET.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")


def escape_pdf_string(text: str) -> str:
    """Escape parenthesis and backslashes for PDF literal text strings."""
    return escape_pdf_literal(text)


class WordToPdfConverter(BaseConverter):
    """Converts DOCX documents to standardized ISO 32000-1 PDF."""

    @property
    def tool_id(self) -> str:
        return "word-to-pdf"

    @property
    def source_formats(self) -> list[str]:
        return [".docx", ".doc"]

    @property
    def target_format(self) -> str:
        return ".pdf"

    @property
    def mime_type(self) -> str:
        return "application/pdf"

    def validate_input(self, source_path: Path) -> None:
        if inspect_office_file(source_path, WORD) and not libreoffice.is_available():
            raise InputValidationError(
                "Legacy .doc files are not supported on this server. Save the document as .docx."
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
                source_paths, output_path, parameters, WORD, warnings
            )
        warnings.append(REDUCED_FIDELITY_WARNING)

        # (style, text, [table_cells if table])
        paragraphs_data: list[tuple[str, str, list[str]]] = []

        with zipfile.ZipFile(src, "r") as zf:
            doc_xml = zf.read(next(n for n in zf.namelist() if WORD.main_part.fullmatch(n)))
            root = ET.fromstring(doc_xml)

            body = next((child for child in root if child.tag.endswith("body")), None)
            if body is None:
                raise InputValidationError("Invalid DOCX: missing <body> tag in document.xml.")

            for element in body:
                tag = element.tag.split("}")[-1] if "}" in element.tag else element.tag

                if tag == "p":
                    # Check paragraph style (e.g. Heading1, Heading2, Title)
                    pPr = next((c for c in element if c.tag.endswith("pPr")), None)
                    p_style = "Normal"
                    if pPr is not None:
                        pStyle = next((c for c in pPr if c.tag.endswith("pStyle")), None)
                        if pStyle is not None:
                            p_style = pStyle.attrib.get(f"{{{W_NS}}}val", "Normal")

                    # Extract all text runs
                    runs = [c for c in element if c.tag.endswith("r")]
                    text_parts = []
                    for r in runs:
                        for child in r:
                            if child.tag.endswith("t") and child.text:
                                text_parts.append(child.text)
                    p_text = "".join(text_parts).strip()
                    if p_text:
                        paragraphs_data.append((p_style, p_text, []))

                elif tag == "tbl":
                    # Extract table rows and cells
                    rows = [c for c in element if c.tag.endswith("tr")]
                    for row in rows:
                        cells = [c for c in row if c.tag.endswith("tc")]
                        cell_texts = []
                        for cell in cells:
                            c_texts = []
                            for p in cell:
                                if p.tag.endswith("p"):
                                    for r in p:
                                        if r.tag.endswith("r"):
                                            for t in r:
                                                if t.tag.endswith("t") and t.text:
                                                    c_texts.append(t.text)
                            cell_texts.append(" ".join(c_texts).strip())
                        if cell_texts:
                            paragraphs_data.append(("Table", " | ".join(cell_texts), cell_texts))

        if not paragraphs_data:
            paragraphs_data.append(("Normal", "(Empty Document)", []))
            warnings.append("Word document contained no printable text elements.")

        # Paginate content onto PDF pages (Standard Letter: 612 x 792 pt, margins 54 pt)
        page_w = 612.0
        page_h = 792.0
        margin_x = 54.0
        margin_top = 54.0
        margin_bottom = 54.0
        line_height = 14.0
        max_lines_per_page = int((page_h - margin_top - margin_bottom) // line_height)

        # Break paragraphs into display lines
        pages_lines: list[list[tuple[str, str]]] = [[]]
        current_page_line_count = 0

        for style, text, _ in paragraphs_data:
            # Simple text wrap at ~75 characters
            words = text.split()
            lines: list[str] = []
            cur_line: list[str] = []
            cur_len = 0
            for w in words:
                if cur_line and (cur_len + len(w) + 1 > 75):
                    lines.append(" ".join(cur_line))
                    cur_line = [w]
                    cur_len = len(w)
                else:
                    cur_line.append(w)
                    cur_len += len(w) + 1
            if cur_line:
                lines.append(" ".join(cur_line))

            for l_idx, line_str in enumerate(lines):
                if current_page_line_count >= max_lines_per_page:
                    pages_lines.append([])
                    current_page_line_count = 0
                pages_lines[-1].append((style if l_idx == 0 else "Normal", line_str))
                current_page_line_count += 1

            # Extra blank line after paragraph
            if current_page_line_count < max_lines_per_page:
                pages_lines[-1].append(("Normal", ""))
                current_page_line_count += 1

        total_pages = len(pages_lines)

        # Compile ISO 32000-1 PDF document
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

        # For each page:
        # page_id = 3 + i * 2
        # contents_id = 4 + i * 2
        for i, page_items in enumerate(pages_lines):
            page_id = 3 + i * 2
            contents_id = 4 + i * 2

            offsets.append(len(out))
            page_obj = (
                f"{page_id} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 {page_w} {page_h} ] "
                f"/Resources << /Font << "
                f"/F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> "
                f"/F2 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> "
                f">> >> /Contents {contents_id} 0 R >>\nendobj\n"
            ).encode("ascii")
            out.extend(page_obj)

            # Generate stream
            stream_buf = io.BytesIO()
            y = page_h - margin_top

            for p_style, line_text in page_items:
                if not line_text:
                    y -= line_height
                    continue

                is_heading = "heading" in p_style.lower() or "title" in p_style.lower()
                font_tag = "/F2 14" if is_heading else "/F1 10"
                escaped = escape_pdf_string(line_text)

                stream_buf.write(
                    f"BT {font_tag} Tf {margin_x:.2f} {y:.2f} Td ({escaped}) Tj ET\n".encode(
                        "latin-1", errors="replace"
                    )
                )
                y -= line_height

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
            f"<< /Title ({escaped_title}) /Producer (Startup-PDF Word Engine) >>\nendobj\n"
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
                "sourceDocument": src.name,
                "paragraphCount": len(paragraphs_data),
            },
            fidelity_capabilities=[
                "layout_preservation",
                "structured_tables",
                "heading_detection",
                "font_substitution_standard_type1",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_pdf(
            output_path, expected_pages=expected.get("expected_pages")
        )


class PdfToWordConverter(BaseConverter):
    """Converts ISO 32000-1 PDF documents into editable ECMA-376 DOCX packages."""

    @property
    def tool_id(self) -> str:
        return "pdf-to-word"

    @property
    def source_formats(self) -> list[str]:
        return [".pdf"]

    @property
    def target_format(self) -> str:
        return ".docx"

    @property
    def mime_type(self) -> str:
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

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

        layout = await run_cancellable(lambda stop: analyze_pdf(src, stop))
        await run_cancellable(lambda _: _write_docx(layout, output_path))
        self.validate_output(output_path, {})

        blocks = [block for page in layout.pages for block in page.blocks]
        return ConversionResult(
            output_path=output_path,
            output_format="docx",
            page_count=len(layout.pages),
            warnings=layout.warnings,
            metadata={
                "paragraphCount": sum(isinstance(b, Paragraph) for b in blocks),
                "tableCount": sum(isinstance(b, Table) for b in blocks),
                "figureCount": sum(isinstance(b, Figure) for b in blocks),
            },
            fidelity_capabilities=[
                "editable_text",
                "flow_reconstruction",
                "table_detection",
                "image_extraction",
                "ocr_status_reporting",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_docx(output_path)


_ALIGNMENTS = {"center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT}


def _add_runs(target: DocxParagraph, runs: list[Run]) -> None:
    for item in runs:
        run = target.add_run(item.text)
        run.font.name = item.style.font
        run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), item.style.font)
        run.font.size = Pt(item.style.size)
        run.font.bold = item.style.bold
        run.font.italic = item.style.italic
        run.font.color.rgb = RGBColor.from_string(item.style.color)


def _add_table(document: DocxDocument, block: Table, available: float) -> None:
    table = document.add_table(rows=block.row_count, cols=len(block.col_widths))
    if block.ruled:
        table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    scale = min(1.0, available / max(1.0, sum(block.col_widths)))
    for column, width in zip(table.columns, block.col_widths, strict=True):
        column.width = Pt(width * scale)
        for cell in column.cells:
            cell.width = Pt(width * scale)
    right_aligned = block.right_aligned_columns()
    for item in block.cells:
        cell = table.cell(item.row, item.col)
        if item.row_span > 1 or item.col_span > 1:
            cell = cell.merge(
                table.cell(item.row + item.row_span - 1, item.col + item.col_span - 1)
            )
        for index, line in enumerate(item.lines):
            target = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
            target.paragraph_format.space_after = Pt(0)
            if item.col in right_aligned and item.col_span == 1:
                target.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            _add_runs(target, line.runs())


def _add_page(
    document: DocxDocument,
    page: PageLayout,
    left: float,
    available: float,
    available_height: float,
) -> None:
    previous: Paragraph | Table | Figure | None = None
    for block in page.blocks:
        gap = 0.0
        if previous is not None:
            # A block above the previous one starts a new column.
            below = block.top >= previous.bottom - 6
            gap = min(36.0, max(0.0, block.top - previous.bottom)) if below else 8.0
        if isinstance(block, Table):
            if isinstance(previous, Table):
                # Word joins adjacent tables unless a paragraph separates them.
                document.add_paragraph().paragraph_format.space_after = Pt(0)
            _add_table(document, block, available)
        elif isinstance(block, Figure):
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(gap)
            paragraph.paragraph_format.space_after = Pt(0)
            offset = block.x0 - left
            if abs(offset - (available - block.width) / 2) < 12 and offset > 12:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            # Leave room for the line around the picture so that it stays on its page.
            scale = min(1.0, available / block.width, 0.95 * available_height / block.height)
            paragraph.add_run().add_picture(
                io.BytesIO(block.image), width=Pt(block.width * scale)
            )
        else:
            style = f"Heading {block.heading}" if block.heading else None
            if block.bullet:
                style = "List Bullet"
            paragraph = document.add_paragraph(style=style)
            spacing = paragraph.paragraph_format
            spacing.space_before = Pt(gap)
            spacing.space_after = Pt(0)
            if block.line_pitch >= block.size:
                spacing.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                spacing.line_spacing = Pt(block.line_pitch)
            else:
                spacing.line_spacing = 1.0
            if block.align in _ALIGNMENTS:
                paragraph.alignment = _ALIGNMENTS[block.align]
            _add_runs(paragraph, block.runs)
            # The paragraph mark sets the size of the list bullet.
            mark = OxmlElement("w:rPr")
            size = OxmlElement("w:sz")
            size.set(qn("w:val"), str(round(block.size * 2)))
            mark.append(size)
            paragraph._element.get_or_add_pPr().append(mark)
        previous = block


def _write_docx(layout: DocumentLayout, output_path: Path) -> None:
    document = Document()
    first = layout.pages[0]
    section = document.sections[0]
    section.page_width, section.page_height = Pt(first.width), Pt(first.height)
    if first.width > first.height:
        section.orientation = WD_ORIENT.LANDSCAPE

    blocks = [block for page in layout.pages for block in page.blocks]
    left = min([72.0, *(max(18.0, block.x0) for block in blocks)])
    right = min([72.0, *(max(18.0, first.width - block.x1) for block in blocks)])
    top = min([72.0, *(max(18.0, block.top) for block in blocks)])
    section.left_margin, section.right_margin = Pt(left), Pt(right)
    # A small bottom margin absorbs differences between the original and substituted fonts.
    bottom = min(36.0, top)
    section.top_margin, section.bottom_margin = Pt(top), Pt(bottom)

    for index, page in enumerate(layout.pages):
        if index:
            paragraph = document.paragraphs[-1] if document.paragraphs else None
            last = document.element.body[-2] if len(document.element.body) > 1 else None
            if paragraph is None or paragraph._element is not last:
                paragraph = document.add_paragraph()
            paragraph.add_run().add_break(WD_BREAK.PAGE)
        _add_page(
            document, page, left, first.width - left - right, first.height - top - bottom
        )
    if not document.element.body.findall(qn("w:p")):
        document.add_paragraph()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(output_path))
