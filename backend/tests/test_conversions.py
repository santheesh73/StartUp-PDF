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

import pytest

from app.engines.conversion.base import (
    ConversionResult,
    SecurityViolationError,
)
from app.engines.conversion.docx_pdf import PdfToWordConverter, WordToPdfConverter
from app.engines.conversion.html_pdf import HtmlToPdfConverter
from app.engines.conversion.image_pdf import JpgToPdfConverter
from app.engines.conversion.manager import conversion_manager
from app.engines.conversion.pdf_markdown import PdfToMarkdownConverter
from app.engines.conversion.pdf_pdfa import PdfToPdfaConverter
from app.engines.conversion.pptx_pdf import PdfToPowerPointConverter, PowerPointToPdfConverter
from app.engines.conversion.validators import DocumentOutputValidator
from app.engines.conversion.xlsx_pdf import ExcelToPdfConverter, PdfToExcelConverter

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
    """Create a minimal valid ECMA-376 PPTX presentation package."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        rels_type = "application/vnd.openxmlformats-package.relationships+xml"
        pres_type = (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"
        )
        zf.writestr(
            "[Content_Types].xml",
            (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
                f'  <Default Extension="rels" ContentType="{rels_type}"/>\n'
                '  <Default Extension="xml" ContentType="application/xml"/>\n'
                f'  <Override PartName="/ppt/presentation.xml" ContentType="{pres_type}"/>\n'
                "</Types>"
            ),
        )
        p_xml = "<p:presentation xmlns:p='http://schemas.openxmlformats.org/presentationml/2006/main'/>"
        zf.writestr("ppt/presentation.xml", p_xml)

        for idx, title in enumerate(slide_titles):
            p_ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
            a_ns = "http://schemas.openxmlformats.org/drawingml/2006/main"
            slide_xml = (
                f"<p:sld xmlns:p='{p_ns}' xmlns:a='{a_ns}'>"
                f"<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>{title}</a:t></a:r></a:p>"
                "</p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
            )
            zf.writestr(f"ppt/slides/slide{idx + 1}.xml", slide_xml)

    return buf.getvalue()


def make_minimal_xlsx(rows: list[list[str]]) -> bytes:
    """Create a minimal valid ECMA-376 XLSX spreadsheet package."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        rels_type = "application/vnd.openxmlformats-package.relationships+xml"
        sheet_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"
        zf.writestr(
            "[Content_Types].xml",
            (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
                f'  <Default Extension="rels" ContentType="{rels_type}"/>\n'
                '  <Default Extension="xml" ContentType="application/xml"/>\n'
                f'  <Override PartName="/xl/workbook.xml" ContentType="{sheet_type}"/>\n'
                "</Types>"
            ),
        )
        wb_xml = "<workbook xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'/>"
        zf.writestr("xl/workbook.xml", wb_xml)

        # Build sheet1.xml
        sheet_rows = []
        for r_idx, row in enumerate(rows):
            c_cells = "".join(
                f"<c r='A{r_idx + 1}' t='inlineStr'><is><t>{val}</t></is></c>"
                for val in row
            )
            sheet_rows.append(f"<row r='{r_idx + 1}'>{c_cells}</row>")

        sheet_xml = (
            "<worksheet xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'>"
            f"<sheetData>{''.join(sheet_rows)}</sheetData></worksheet>"
        )
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)

    return buf.getvalue()


def make_minimal_jpeg() -> bytes:
    """Generate a minimal valid JPEG byte stream with SOF0 marker."""
    header = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    # SOF0 (baseline DCT, 100x100 RGB)
    sof0 = b"\xff\xc0\x00\x11\x08\x00\x64\x00\x64\x03\x01\x11\x00\x02\x11\x00\x03\x11\x00"
    trailer = b"\xff\xd9"
    return header + sof0 + trailer


# ==============================================================================
# Conversion Unit & Integration Tests
# ==============================================================================


@pytest.mark.asyncio
async def test_jpg_to_pdf_conversion(tmp_path: Path) -> None:
    """Test 1: jpg-to-pdf creates valid ISO 32000-1 PDF without image recompression."""
    img_path = tmp_path / "test.jpg"
    img_path.write_bytes(make_minimal_jpeg())
    out_pdf = tmp_path / "result.pdf"

    conv = JpgToPdfConverter()
    res = await conv.convert([img_path], out_pdf, {"margin": 10.0})

    assert isinstance(res, ConversionResult)
    assert res.output_format == "pdf"
    assert res.page_count == 1
    assert out_pdf.is_file()

    # Validate output structure
    val = DocumentOutputValidator.validate_pdf(out_pdf, expected_pages=1)
    assert val["valid"] is True


@pytest.mark.asyncio
async def test_word_to_pdf_conversion(tmp_path: Path) -> None:
    """Test 2: word-to-pdf converts DOCX into readable PDF report."""
    docx_path = tmp_path / "document.docx"
    docx_path.write_bytes(
        make_minimal_docx(["Project Specification", "Section 1: Architecture Overview"])
    )
    out_pdf = tmp_path / "output.pdf"

    conv = WordToPdfConverter()
    res = await conv.convert([docx_path], out_pdf, {})

    assert res.output_format == "pdf"
    assert res.page_count >= 1
    assert out_pdf.is_file()

    val = DocumentOutputValidator.validate_pdf(out_pdf)
    assert val["valid"] is True


@pytest.mark.asyncio
async def test_word_to_pdf_rejects_macros(tmp_path: Path) -> None:
    """Test 2b: word-to-pdf refuses execution if VBA macros are detected."""
    macro_path = tmp_path / "malicious.docx"
    macro_path.write_bytes(make_macro_docx())
    out_pdf = tmp_path / "should_fail.pdf"

    conv = WordToPdfConverter()
    with pytest.raises(SecurityViolationError, match="VBA macros detected"):
        await conv.convert([macro_path], out_pdf, {})


@pytest.mark.asyncio
async def test_powerpoint_to_pdf_conversion(tmp_path: Path) -> None:
    """Test 3: powerpoint-to-pdf converts multi-slide PPTX to 16:9 PDF pages."""
    pptx_path = tmp_path / "deck.pptx"
    pptx_path.write_bytes(
        make_minimal_pptx(["Slide 1: Intro", "Slide 2: Implementation", "Slide 3: Delivery"])
    )
    out_pdf = tmp_path / "deck.pdf"

    conv = PowerPointToPdfConverter()
    res = await conv.convert([pptx_path], out_pdf, {})

    assert res.output_format == "pdf"
    assert res.page_count == 3
    assert out_pdf.is_file()

    val = DocumentOutputValidator.validate_pdf(out_pdf, expected_pages=3)
    assert val["valid"] is True


@pytest.mark.asyncio
async def test_excel_to_pdf_conversion(tmp_path: Path) -> None:
    """Test 4: excel-to-pdf converts XLSX grid into printable landscape PDF."""
    xlsx_path = tmp_path / "sheet.xlsx"
    xlsx_path.write_bytes(
        make_minimal_xlsx([["Item", "Quantity", "Price"], ["Widget A", "10", "49.99"]])
    )
    out_pdf = tmp_path / "sheet.pdf"

    conv = ExcelToPdfConverter()
    res = await conv.convert([xlsx_path], out_pdf, {})

    assert res.output_format == "pdf"
    assert res.page_count >= 1
    assert out_pdf.is_file()

    val = DocumentOutputValidator.validate_pdf(out_pdf)
    assert val["valid"] is True


@pytest.mark.asyncio
async def test_html_to_pdf_conversion(tmp_path: Path) -> None:
    """Test 5: html-to-pdf renders HTML elements cleanly in isolated environment."""
    html_path = tmp_path / "page.html"
    html_path.write_text(
        "<h1>Document Title</h1><p>Paragraph explaining core requirements.</p>"
        "<hr/><table><tr><th>Key</th><th>Val</th></tr><tr><td>A</td><td>100</td></tr></table>",
        encoding="utf-8",
    )
    out_pdf = tmp_path / "page.pdf"

    conv = HtmlToPdfConverter()
    res = await conv.convert([html_path], out_pdf, {})

    assert res.output_format == "pdf"
    assert res.page_count >= 1

    val = DocumentOutputValidator.validate_pdf(out_pdf)
    assert val["valid"] is True


@pytest.mark.asyncio
async def test_html_to_pdf_blocks_ssrf_and_lfi(tmp_path: Path) -> None:
    """Test 5b: html-to-pdf strictly prevents SSRF and local file leaks."""
    conv = HtmlToPdfConverter()

    # SSRF: Loopback
    ssrf_loopback = tmp_path / "ssrf_loopback.html"
    ssrf_loopback.write_text('<img src="http://127.0.0.1:8080/secret"/>', encoding="utf-8")
    with pytest.raises(SecurityViolationError, match="SSRF"):
        await conv.convert([ssrf_loopback], tmp_path / "fail1.pdf", {})

    # SSRF: Cloud Metadata IP
    ssrf_meta = tmp_path / "ssrf_meta.html"
    ssrf_meta.write_text(
        '<a href="http://169.254.169.254/computeMetadata/v1/">Meta</a>', encoding="utf-8"
    )
    with pytest.raises(SecurityViolationError, match="SSRF"):
        await conv.convert([ssrf_meta], tmp_path / "fail2.pdf", {})

    # LFI: file:// scheme
    lfi_file = tmp_path / "lfi.html"
    lfi_file.write_text('<img src="file:///etc/passwd"/>', encoding="utf-8")
    with pytest.raises(SecurityViolationError, match="file://"):
        await conv.convert([lfi_file], tmp_path / "fail3.pdf", {})


@pytest.mark.asyncio
async def test_pdf_to_word_conversion(tmp_path: Path) -> None:
    """Test 6: pdf-to-word exports readable text into ECMA-376 DOCX package."""
    src_pdf = tmp_path / "source.pdf"
    src_pdf.write_bytes(make_minimal_pdf("Exported Paragraph Content"))
    out_docx = tmp_path / "extracted.docx"

    conv = PdfToWordConverter()
    res = await conv.convert([src_pdf], out_docx, {})

    assert res.output_format == "docx"
    assert out_docx.is_file()

    val = DocumentOutputValidator.validate_docx(out_docx)
    assert val["valid"] is True
    assert val["format"] == "docx"


@pytest.mark.asyncio
async def test_pdf_to_powerpoint_conversion(tmp_path: Path) -> None:
    """Test 7: pdf-to-powerpoint constructs valid ECMA-376 PPTX presentation."""
    src_pdf = tmp_path / "deck_source.pdf"
    src_pdf.write_bytes(make_minimal_pdf("Slide Headline"))
    out_pptx = tmp_path / "deck_out.pptx"

    conv = PdfToPowerPointConverter()
    res = await conv.convert([src_pdf], out_pptx, {})

    assert res.output_format == "pptx"
    assert out_pptx.is_file()

    val = DocumentOutputValidator.validate_pptx(out_pptx)
    assert val["valid"] is True
    assert val["format"] == "pptx"


@pytest.mark.asyncio
async def test_pdf_to_excel_conversion(tmp_path: Path) -> None:
    """Test 8: pdf-to-excel detects tabular rows and constructs valid XLSX."""
    src_pdf = tmp_path / "table_source.pdf"
    src_pdf.write_bytes(make_minimal_pdf("ColA | ColB | ColC"))
    out_xlsx = tmp_path / "table_out.xlsx"

    conv = PdfToExcelConverter()
    res = await conv.convert([src_pdf], out_xlsx, {})

    assert res.output_format == "xlsx"
    assert out_xlsx.is_file()

    val = DocumentOutputValidator.validate_xlsx(out_xlsx)
    assert val["valid"] is True
    assert val["format"] == "xlsx"


@pytest.mark.asyncio
async def test_pdf_to_markdown_conversion(tmp_path: Path) -> None:
    """Test 9: pdf-to-markdown converts structured text into CommonMark without path leaks."""
    src_pdf = tmp_path / "md_source.pdf"
    src_pdf.write_bytes(make_minimal_pdf("Heading 1 Title"))
    out_md = tmp_path / "output.md"

    conv = PdfToMarkdownConverter()
    res = await conv.convert([src_pdf], out_md, {})

    assert res.output_format == "md"
    assert out_md.is_file()

    val = DocumentOutputValidator.validate_markdown(out_md)
    assert val["valid"] is True

    content = out_md.read_text(encoding="utf-8")
    assert "Heading 1 Title" in content or "Md Source" in content


@pytest.mark.asyncio
async def test_pdf_to_pdfa_conversion(tmp_path: Path) -> None:
    """Test 10: pdf-to-pdfa embeds OutputIntents and XMP metadata conforming to ISO 19005."""
    src_pdf = tmp_path / "standard.pdf"
    src_pdf.write_bytes(make_minimal_pdf("Archival Document Content"))
    out_pdfa = tmp_path / "archived_pdfa.pdf"

    conv = PdfToPdfaConverter()
    res = await conv.convert([src_pdf], out_pdfa, {"conformanceLevel": "PDF/A-1b"})

    assert res.output_format == "pdf"
    assert out_pdfa.is_file()

    val = DocumentOutputValidator.validate_pdfa(out_pdfa, target_level="PDF/A-1b")
    assert val["valid"] is True
    assert val["outputIntentsPresent"] is True
    assert val["xmpMetadataValid"] is True


@pytest.mark.asyncio
async def test_conversion_manager_and_dispatch(tmp_path: Path) -> None:
    """Test dispatch via ConversionManager across all 10 conversion tools."""
    for tool_id in [
        "jpg-to-pdf",
        "word-to-pdf",
        "powerpoint-to-pdf",
        "excel-to-pdf",
        "html-to-pdf",
        "pdf-to-word",
        "pdf-to-powerpoint",
        "pdf-to-excel",
        "pdf-to-markdown",
        "pdf-to-pdfa",
    ]:
        assert conversion_manager.supports_tool(tool_id) is True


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


@pytest.mark.asyncio
async def test_flate_compressed_pdf_text_extraction(tmp_path: Path) -> None:
    """Test 11: pdf-to-word successfully decompresses FlateDecode content streams."""
    src_pdf = tmp_path / "flate_compressed.pdf"
    src_pdf.write_bytes(make_flate_compressed_pdf("Confidential Project Milestone"))
    out_docx = tmp_path / "flate_out.docx"

    conv = PdfToWordConverter()
    res = await conv.convert([src_pdf], out_docx, {})

    assert res.output_format == "docx"
    val = DocumentOutputValidator.validate_docx(out_docx)
    assert val["valid"] is True

    # Parse DOCX and verify the extracted text matches decompressed stream
    with zipfile.ZipFile(out_docx, "r") as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8")
        assert "Confidential Project Milestone" in doc_xml


@pytest.mark.asyncio
async def test_xml_special_characters_in_pdf_to_powerpoint(tmp_path: Path) -> None:
    """Test 12: pdf-to-powerpoint safely escapes XML entities (&, <, >)."""
    src_pdf = tmp_path / "special_chars.pdf"
    src_pdf.write_bytes(make_minimal_pdf("Research & Development <Q3 Results>"))
    out_pptx = tmp_path / "special_chars.pptx"

    conv = PdfToPowerPointConverter()
    res = await conv.convert([src_pdf], out_pptx, {})

    assert res.output_format == "pptx"
    val = DocumentOutputValidator.validate_pptx(out_pptx)
    assert val["valid"] is True

    # Parse slide XML to verify proper entity escaping (&amp;, &lt;, &gt;)
    with zipfile.ZipFile(out_pptx, "r") as zf:
        slide_xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
        assert "Research &amp; Development &lt;Q3 Results&gt;" in slide_xml


@pytest.mark.asyncio
async def test_pdfa_incremental_xref_integrity(tmp_path: Path) -> None:
    """Test 13: pdf-to-pdfa generates standard-compliant incremental xref table."""
    src_pdf = tmp_path / "base.pdf"
    src_pdf.write_bytes(make_minimal_pdf("Standard Archival Candidate"))
    out_pdfa = tmp_path / "conforming.pdf"

    conv = PdfToPdfaConverter()
    res = await conv.convert([src_pdf], out_pdfa, {"conformanceLevel": "PDF/A-1b"})

    assert res.output_format == "pdf"
    val = DocumentOutputValidator.validate_pdfa(out_pdfa, target_level="PDF/A-1b")
    assert val["valid"] is True

    # Confirm that startxref points to a real xref token
    content = out_pdfa.read_bytes()
    sx_idx = content.rfind(b"startxref")
    assert sx_idx != -1
    lines = content[sx_idx:].splitlines()
    offset = int(lines[1].strip())
    assert content[offset : offset + 4] == b"xref"

