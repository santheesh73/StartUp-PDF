"""Unit and Integration Tests for Phase 9 Document Conversion Subsystem.

Validates all 10 canonical document conversion paths:
1. jpg-to-pdf
2. word-to-pdf
3. powerpoint-to-pdf
4. excel-to-pdf
5. html-to-pdf
6. pdf-to-word
7. pdf-to-powerpoint
8. pdf-to-excel
9. pdf-to-markdown
10. pdf-to-pdfa

Verifies output format invariants, SSRF blocking in HTML, and macro rejection in Word.
"""

import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from docx import Document
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation

from app.engines.pdf import verapdf
from app.engines.pdf.document import ToolError
from app.engines.pdf.registry import TOOLS
from tests.real.helpers import assert_valid_output, pdfium_text, run_tool

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


# ==============================================================================
# Fixture Factory Helpers
# ==============================================================================


def make_minimal_pdf(text: str = "Test Document Heading") -> bytes:
    """Generate a valid ISO 32000-1 PDF document with embedded text stream."""
    stream_content = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET\n".encode("latin-1")
    stream_len = len(stream_content)

    body = (
        b"%PDF-1.7\n%\xff\xff\xff\xff\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Count 1 /Kids [ 3 0 R ] >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
        b"/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> "
        b"/Contents 4 0 R >>\nendobj\n"
        b"4 0 obj\n<< /Length " + str(stream_len).encode("ascii") + b" >>\nstream\n"
        + stream_content
        + b"endstream\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f \n"
        b"0000000015 00000 n \n"
        b"0000000074 00000 n \n"
        b"0000000133 00000 n \n"
        b"0000000300 00000 n \n"
        b"trailer\n<< /Size 5 /Root 1 0 R >>\n"
        b"startxref\n450\n%%EOF\n"
    )
    return body


def make_minimal_docx(paragraphs: list[str]) -> bytes:
    """Create a minimal valid ECMA-376 DOCX package archive."""
    buf = io.BytesIO()
    doc_root = ET.Element(f"{{{W_NS}}}document")
    doc_body = ET.SubElement(doc_root, f"{{{W_NS}}}body")

    for p_text in paragraphs:
        p_elem = ET.SubElement(doc_body, f"{{{W_NS}}}p")
        r_elem = ET.SubElement(p_elem, f"{{{W_NS}}}r")
        t_elem = ET.SubElement(r_elem, f"{{{W_NS}}}t")
        t_elem.text = p_text

    doc_xml = ET.tostring(doc_root, encoding="utf-8", xml_declaration=True)

    rels_type = "application/vnd.openxmlformats-package.relationships+xml"
    doc_type = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
    )
    office_rel = (
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    )

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
                f'  <Default Extension="rels" ContentType="{rels_type}"/>\n'
                '  <Default Extension="xml" ContentType="application/xml"/>\n'
                f'  <Override PartName="/word/document.xml" ContentType="{doc_type}"/>\n'
                "</Types>"
            ),
        )
        zf.writestr(
            "_rels/.rels",
            (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                f'  <Relationship Id="rId1" Type="{office_rel}" Target="word/document.xml"/>\n'
                "</Relationships>"
            ),
        )
        zf.writestr("word/document.xml", doc_xml)

    return buf.getvalue()


def make_macro_docx() -> bytes:
    """Create a DOCX containing embedded VBA macros (vbaProject.bin)."""
    base = make_minimal_docx(["Document with malicious macro"])
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base), "r") as src_zf:
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst_zf:
            for item in src_zf.infolist():
                dst_zf.writestr(item.filename, src_zf.read(item.filename))
            macro_bytes = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1ExecutableMacro"
            dst_zf.writestr("word/vbaProject.bin", macro_bytes)
    return buf.getvalue()


def make_minimal_pptx(slide_titles: list[str]) -> bytes:
    """The old one had no list of slides, so no program could open it."""
    presentation, buf = Presentation(), io.BytesIO()
    for title in slide_titles:
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = title
    presentation.save(buf)
    return buf.getvalue()


def make_minimal_xlsx(rows: list[list[str]]) -> bytes:
    """The old one had no list of sheets, so no program could open it."""
    workbook, buf = Workbook(), io.BytesIO()
    for row in rows:
        workbook.worksheets[0].append(row)
    workbook.save(buf)
    return buf.getvalue()


# ==============================================================================
# Conversion Unit & Integration Tests
# ==============================================================================


def test_jpg_to_pdf_conversion(tmp_path: Path) -> None:
    """Test 1: jpg-to-pdf shows the picture. The old test image had no picture data at all."""
    img_path = tmp_path / "test.jpg"
    Image.new("RGB", (100, 100), "red").save(img_path)
    out_pdf = tmp_path / "result.pdf"

    TOOLS["jpg-to-pdf"]([img_path], out_pdf, {"margin": 10.0})

    page = pdfium.PdfDocument(out_pdf)[0]
    width, height = page.get_size()
    red, green, blue = page.render().to_pil().getpixel((int(width / 2), int(height / 2)))
    assert red > 200 and green < 60 and blue < 60


def to_pdf(tool: str, folder: Path, data: bytes, pages: int, *texts: str) -> None:
    source, output = folder / "source", folder / "output"
    source.write_bytes(data)
    assert run_tool(tool, source, output)["pageCount"] == pages
    assert_valid_output(output, pages)
    text = "\n".join(pdfium_text(output, number) for number in range(1, pages + 1))
    for expected in texts:
        assert expected in text


def test_word_to_pdf_conversion(tmp_path: Path) -> None:
    lines = ["Project Specification", "Section 1: Architecture Overview"]
    to_pdf("word-to-pdf", tmp_path, make_minimal_docx(lines), 1, *lines)


def test_word_to_pdf_rejects_macros(tmp_path: Path) -> None:
    with pytest.raises(ToolError, match="contains macros"):
        to_pdf("word-to-pdf", tmp_path, make_macro_docx(), 1)
    assert not (tmp_path / "output").exists()


def test_powerpoint_to_pdf_conversion(tmp_path: Path) -> None:
    titles = ["Slide 1: Intro", "Slide 2: Implementation", "Slide 3: Delivery"]
    to_pdf("powerpoint-to-pdf", tmp_path, make_minimal_pptx(titles), 3, *titles)


def test_excel_to_pdf_conversion(tmp_path: Path) -> None:
    rows = [["Item", "Quantity", "Price"], ["Widget A", "10", "49.99"]]
    to_pdf("excel-to-pdf", tmp_path, make_minimal_xlsx(rows), 1, *rows[0], *rows[1])


def test_html_to_pdf_conversion(tmp_path: Path) -> None:
    html = (
        b"<h1>Document Title</h1><p>Paragraph explaining core requirements.</p>"
        b"<hr/><table><tr><th>Key</th><th>Val</th></tr><tr><td>A</td><td>100</td></tr></table>"
    )
    to_pdf("html-to-pdf", tmp_path, html, 1, "Document Title", "core requirements", "Val", "100")


@pytest.mark.parametrize("tag", [
    '<img src="http://127.0.0.1:8080/secret"/>',
    '<img src="http://169.254.169.254/computeMetadata/v1/"/>',
    '<img src="file:///etc/passwd"/>',
])
def test_html_to_pdf_blocks_ssrf_and_lfi(tag: str, tmp_path: Path) -> None:
    """The address is not loaded, and the user is told. See also tests/real/test_html.py."""
    source = tmp_path / "source"
    source.write_text(f"<p>Text</p>{tag}")
    result = run_tool("html-to-pdf", source, tmp_path / "output")
    assert "root:" not in pdfium_text(tmp_path / "output", 1)
    assert result["warnings"]


def from_pdf(tool: str, folder: Path, data: bytes) -> Path:
    source, output = folder / "source", folder / "output"
    source.write_bytes(data)
    assert run_tool(tool, source, output)["pageCount"] == 1
    return output


def test_pdf_to_word_conversion(tmp_path: Path) -> None:
    output = from_pdf("pdf-to-word", tmp_path, make_minimal_pdf("Exported Paragraph Content"))
    assert [p.text for p in Document(output).paragraphs] == ["Exported Paragraph Content"]


def test_pdf_to_powerpoint_conversion(tmp_path: Path) -> None:
    output = from_pdf("pdf-to-powerpoint", tmp_path, make_minimal_pdf("Slide Headline"))
    (slide,) = Presentation(output).slides
    assert slide.notes_slide.notes_text_frame.text == "Slide Headline"


def test_pdf_to_excel_conversion(tmp_path: Path) -> None:
    """One line of text with bars in it is no table. The old test expected a workbook."""
    with pytest.raises(ToolError, match="No tables"):
        from_pdf("pdf-to-excel", tmp_path, make_minimal_pdf("ColA | ColB | ColC"))


def test_pdf_to_markdown_conversion(tmp_path: Path) -> None:
    output = from_pdf("pdf-to-markdown", tmp_path, make_minimal_pdf("Heading 1 Title"))
    assert output.read_text() == "Heading 1 Title\n"


def test_all_conversions_are_registered() -> None:
    assert {
        "jpg-to-pdf", "word-to-pdf", "powerpoint-to-pdf", "excel-to-pdf", "html-to-pdf",
        "pdf-to-word", "pdf-to-powerpoint", "pdf-to-excel", "pdf-to-markdown", "pdf-to-pdfa",
    } <= set(TOOLS)


def make_flate_compressed_pdf(text: str = "Compressed Stream Text") -> bytes:
    """Generate a valid ISO 32000-1 PDF with a zlib FlateDecode compressed stream."""
    import zlib

    raw_stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET\n".encode("latin-1")
    compressed = zlib.compress(raw_stream)

    return (
        b"%PDF-1.7\n%\xff\xff\xff\xff\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Count 1 /Kids [ 3 0 R ] >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
        b"/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> "
        b"/Contents 4 0 R >>\nendobj\n"
        b"4 0 obj\n<< /Length " + str(len(compressed)).encode("ascii")
        + b" /Filter /FlateDecode >>\nstream\n"
        + compressed
        + b"\nendstream\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f \n"
        b"0000000015 00000 n \n"
        b"0000000074 00000 n \n"
        b"0000000133 00000 n \n"
        b"0000000300 00000 n \n"
        b"trailer\n<< /Size 5 /Root 1 0 R >>\n"
        b"startxref\n450\n%%EOF\n"
    )


def test_flate_compressed_pdf_text_extraction(tmp_path: Path) -> None:
    data = make_flate_compressed_pdf("Confidential Project Milestone")
    output = from_pdf("pdf-to-word", tmp_path, data)
    assert Document(output).paragraphs[0].text == "Confidential Project Milestone"


def test_xml_special_characters_in_pdf_to_powerpoint(tmp_path: Path) -> None:
    text = "Research & Development <Q3 Results>"
    output = from_pdf("pdf-to-powerpoint", tmp_path, make_minimal_pdf(text))
    (slide,) = Presentation(output).slides
    assert slide.notes_slide.notes_text_frame.text == text


def test_pdf_to_pdfa_conversion(tmp_path: Path) -> None:
    """Test 10: the real validator, and not our own check, decides whether it is PDF/A."""
    src_pdf = tmp_path / "standard.pdf"
    src_pdf.write_bytes(make_minimal_pdf("Archival Document Content"))
    out_pdfa = tmp_path / "archived_pdfa.pdf"

    TOOLS["pdf-to-pdfa"]([src_pdf], out_pdfa, {"conformanceLevel": "PDF/A-1b"})

    valid, failures = verapdf.check(out_pdfa, "1b")
    assert valid, failures
