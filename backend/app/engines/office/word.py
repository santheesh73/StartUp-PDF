"""Writes an analyzed PDF as a Word document."""

import io
from pathlib import Path

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from docx.text.paragraph import Paragraph as DocxParagraph

from app.engines.office.layout import DocumentLayout, Figure, PageLayout, Paragraph, Run, Table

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
        # Word keeps a second set of these for scripts such as Tamil
        run.font.cs_bold = item.style.bold
        run.font.cs_italic = item.style.italic
        properties = run._element.get_or_add_rPr()
        properties.get_or_add_rFonts().set(qn("w:cs"), item.style.font)
        size = OxmlElement("w:szCs")
        size.set(qn("w:val"), str(round(item.style.size * 2)))
        properties.find(qn("w:sz")).addnext(size)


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


def write_docx(layout: DocumentLayout, output_path: Path) -> None:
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
