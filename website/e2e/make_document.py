"""Make a document for the browser tests: python make_document.py docx|pptx|xlsx|table.pdf out"""

import sys

from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table

kind, target = sys.argv[1:]
if kind == "docx":
    document = Document()
    document.add_heading("Quarterly report", 1)
    document.add_paragraph("வணக்கம் தமிழ் ஆவணம்")
    document.add_page_break()
    document.add_paragraph("Second page")
    document.save(target)
elif kind == "pptx":
    presentation = Presentation()
    for title in ("First slide", "Second slide"):
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = title
    presentation.save(target)
elif kind == "xlsx":
    workbook = Workbook()
    workbook.worksheets[0].append(["Hidden plan"])
    sheet = workbook.create_sheet("Costs")
    for row in (["Rent", 1200], ["Power", 300], ["Total", "=B1+B2"]):
        sheet.append(row)
    workbook.save(target)
else:
    rows = [["Item", "Qty", "Price"], ["Apple", "3", "1.5"], ["Pear", "12", "2.25"]]
    table = Table(rows, colWidths=100, style=[("GRID", (0, 0), (-1, -1), 1, colors.black)])
    title = Paragraph("Price list", getSampleStyleSheet()["Title"])
    SimpleDocTemplate(target).build([title, table])
