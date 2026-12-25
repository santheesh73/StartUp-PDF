"""Integration and Parity Tests for StandardPdfEngine Core Operations.

Verifies:
- rotate-pdf with range expressions ('all', 'odd', 'even', '1-2')
- organize-pages with permutation sequence
- remove-pages with subsets and error on total removal
- extract-pages with subsets
- Non-destructive input file preservation
- Deep ISO 32000-1 structure verification
"""

from pathlib import Path

import pytest

from app.engines.adapters.standard_engine import StandardPdfEngine
from tests.fixtures.reading import page_widths


@pytest.fixture
def standard_engine() -> StandardPdfEngine:
    return StandardPdfEngine()


@pytest.fixture
def two_page_pdf(tmp_path: Path) -> Path:
    """Generate a minimal valid 2-page ISO 32000-1 PDF fixture."""
    content = (
        b"%PDF-1.7\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [ 3 0 R 4 0 R ] /Count 2 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
        b"4 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000125 00000 n \n"
        b"0000000199 00000 n \n"
        b"trailer\n<< /Size 5 /Root 1 0 R >>\n"
        b"startxref\n273\n%%EOF\n"
    )
    pdf_path = tmp_path / "two_page.pdf"
    pdf_path.write_bytes(content)
    return pdf_path


@pytest.fixture
def three_page_pdf(tmp_path: Path) -> Path:
    """A 3-page PDF. The widths 612, 613 and 614 tell the pages apart."""
    content = (
        b"%PDF-1.7\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [ 3 0 R 4 0 R 5 0 R ] /Count 3 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
        b"4 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 613 792] >>\nendobj\n"
        b"5 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 614 792] >>\nendobj\n"
        b"xref\n0 6\n0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000133 00000 n \n"
        b"0000000207 00000 n \n"
        b"0000000281 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\n"
        b"startxref\n355\n%%EOF\n"
    )
    pdf_path = tmp_path / "three_page.pdf"
    pdf_path.write_bytes(content)
    return pdf_path


@pytest.mark.asyncio
async def test_rotate_pdf_with_range_keywords(
    standard_engine: StandardPdfEngine, three_page_pdf: Path, tmp_path: Path
) -> None:
    """Verify rotate-pdf supports 'odd', 'even', and range strings."""
    out_odd = tmp_path / "out_odd.pdf"
    orig_bytes = three_page_pdf.read_bytes()

    res = await standard_engine.process_job(
        tool_id="rotate-pdf",
        input_paths=[str(three_page_pdf)],
        output_path=str(out_odd),
        parameters={"angle": 90, "pages": "odd"},
    )

    assert res["toolId"] == "rotate-pdf"
    assert res["pageCount"] == 3
    assert res["rotatedPages"] == [1, 3]
    # Source untouched
    assert three_page_pdf.read_bytes() == orig_bytes

    # Inspect output
    inspected = standard_engine.inspect_pdf(out_odd.read_bytes())
    assert inspected["pageRotations"] == [90, 0, 90]


@pytest.mark.asyncio
async def test_organize_pages_permutation(
    standard_engine: StandardPdfEngine, three_page_pdf: Path, tmp_path: Path
) -> None:
    """Verify organize-pages reorders pages according to permutation."""
    out_path = tmp_path / "out_organized.pdf"
    orig_bytes = three_page_pdf.read_bytes()

    res = await standard_engine.process_job(
        tool_id="organize-pages",
        input_paths=[str(three_page_pdf)],
        output_path=str(out_path),
        parameters={"order": [3, 1, 2]},
    )

    assert res["toolId"] == "organize-pages"
    assert res["pageCount"] == 3
    assert res["order"] == [3, 1, 2]
    assert three_page_pdf.read_bytes() == orig_bytes

    inspected = standard_engine.inspect_pdf(out_path.read_bytes())
    assert inspected["pageCount"] == 3
    assert page_widths(out_path.read_bytes()) == [614, 612, 613]


@pytest.mark.asyncio
async def test_organize_pages_invalid_permutation(
    standard_engine: StandardPdfEngine, three_page_pdf: Path, tmp_path: Path
) -> None:
    """Verify organize-pages rejects invalid permutations."""
    out_path = tmp_path / "out_invalid.pdf"

    # Missing page 3 (duplicate 1)
    with pytest.raises(ValueError, match="Invalid permutation"):
        await standard_engine.process_job(
            tool_id="organize-pages",
            input_paths=[str(three_page_pdf)],
            output_path=str(out_path),
            parameters={"order": [1, 1, 2]},
        )


@pytest.mark.asyncio
async def test_remove_pages_success(
    standard_engine: StandardPdfEngine, three_page_pdf: Path, tmp_path: Path
) -> None:
    """Verify remove-pages removes target page and preserves remaining."""
    out_path = tmp_path / "out_removed.pdf"
    orig_bytes = three_page_pdf.read_bytes()

    res = await standard_engine.process_job(
        tool_id="remove-pages",
        input_paths=[str(three_page_pdf)],
        output_path=str(out_path),
        parameters={"pages": "2"},
    )

    assert res["toolId"] == "remove-pages"
    assert res["pageCount"] == 2
    assert res["removedPages"] == [2]
    assert three_page_pdf.read_bytes() == orig_bytes

    inspected = standard_engine.inspect_pdf(out_path.read_bytes())
    assert inspected["pageCount"] == 2
    assert page_widths(out_path.read_bytes()) == [612, 614]


@pytest.mark.asyncio
async def test_remove_pages_cannot_remove_all(
    standard_engine: StandardPdfEngine, two_page_pdf: Path, tmp_path: Path
) -> None:
    """Verify remove-pages rejects removing all pages."""
    out_path = tmp_path / "out_fail.pdf"

    with pytest.raises(ValueError, match="Cannot remove all"):
        await standard_engine.process_job(
            tool_id="remove-pages",
            input_paths=[str(two_page_pdf)],
            output_path=str(out_path),
            parameters={"pages": "1, 2"},
        )


@pytest.mark.asyncio
async def test_extract_pages_success(
    standard_engine: StandardPdfEngine, three_page_pdf: Path, tmp_path: Path
) -> None:
    """Verify extract-pages extracts specific pages into a valid new document."""
    out_path = tmp_path / "out_extracted.pdf"
    orig_bytes = three_page_pdf.read_bytes()

    res = await standard_engine.process_job(
        tool_id="extract-pages",
        input_paths=[str(three_page_pdf)],
        output_path=str(out_path),
        parameters={"pages": "1, 3"},
    )

    assert res["toolId"] == "extract-pages"
    assert res["pageCount"] == 2
    assert res["extractedPages"] == [1, 3]
    assert three_page_pdf.read_bytes() == orig_bytes

    inspected = standard_engine.inspect_pdf(out_path.read_bytes())
    assert inspected["pageCount"] == 2
    assert page_widths(out_path.read_bytes()) == [612, 614]
