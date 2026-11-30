import tempfile
from pathlib import Path

import pytest

from app.engines.adapters.standard_engine import (
    PdfParsingError,
    StandardPdfEngine,
)
from tests.fixtures.sample_pdfs import SamplePdfFixtures


@pytest.mark.asyncio
async def test_standard_engine_supports_rotate_pdf() -> None:
    engine = StandardPdfEngine()
    assert engine.is_available is True
    assert engine.supports_tool("rotate-pdf") is True
    assert engine.supports_tool("merge-pdf") is True
    assert engine.supports_tool("split-pdf") is True
    assert engine.supports_tool("page-numbers") is True
    assert engine.supports_tool("watermark") is True
    assert engine.supports_tool("crop-pdf") is True
    assert engine.supports_tool("pdf-to-jpg") is True
    assert engine.supports_tool("compress-pdf") is False
    assert engine.supports_tool("ocr-pdf") is True


def test_standard_engine_inspect_pdf() -> None:
    engine = StandardPdfEngine()
    geometries = [(612, 792, 0), (612, 792, 90), (612, 792, 180)]
    pdf_bytes = SamplePdfFixtures.create_multi_page_pdf(3, page_geometries=geometries)
    inspection = engine.inspect_pdf(pdf_bytes)

    assert inspection["pageCount"] == 3
    assert len(inspection["pageObjectIds"]) == 3
    assert inspection["pageRotations"] == [0, 90, 180]
    assert inspection["isEncrypted"] is False


@pytest.mark.asyncio
async def test_standard_engine_rotate_all_pages() -> None:
    engine = StandardPdfEngine()
    geometries = [(612, 792, 0), (612, 792, 90)]
    pdf_bytes = SamplePdfFixtures.create_multi_page_pdf(2, page_geometries=geometries)

    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = Path(temp_dir) / "input.pdf"
        output_path = Path(temp_dir) / "output.pdf"
        input_path.write_bytes(pdf_bytes)

        # Rotate all pages by 90 degrees
        result = await engine.process_job(
            tool_id="rotate-pdf",
            input_paths=[str(input_path)],
            output_path=str(output_path),
            parameters={"angle": 90},
        )

        assert result["toolId"] == "rotate-pdf"
        assert result["pageCount"] == 2
        assert result["angle"] == 90
        assert output_path.is_file()

        # Re-parse output to verify invariants
        out_bytes = output_path.read_bytes()
        out_inspection = engine.inspect_pdf(out_bytes)
        assert out_inspection["pageCount"] == 2
        # Original: [0, 90] + 90 -> Expected: [90, 180]
        assert out_inspection["pageRotations"] == [90, 180]


@pytest.mark.asyncio
async def test_standard_engine_rotate_specific_page() -> None:
    engine = StandardPdfEngine()
    pdf_bytes = SamplePdfFixtures.create_multi_page_pdf(3)

    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = Path(temp_dir) / "multi.pdf"
        output_path = Path(temp_dir) / "rotated_p2.pdf"
        input_path.write_bytes(pdf_bytes)

        # Rotate only page 2 by 180 degrees
        result = await engine.process_job(
            tool_id="rotate-pdf",
            input_paths=[str(input_path)],
            output_path=str(output_path),
            parameters={"angle": 180, "pages": [2]},
        )

        assert result["rotatedPages"] == [2]

        out_inspection = engine.inspect_pdf(output_path.read_bytes())
        assert out_inspection["pageCount"] == 3
        # Page 1: 0, Page 2: 180, Page 3: 0
        assert out_inspection["pageRotations"] == [0, 180, 0]


@pytest.mark.asyncio
async def test_standard_engine_rejection_of_invalid_parameters() -> None:
    engine = StandardPdfEngine()
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()

    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = Path(temp_dir) / "single.pdf"
        output_path = Path(temp_dir) / "out.pdf"
        input_path.write_bytes(pdf_bytes)

        # Invalid angle: 45 degrees
        with pytest.raises(ValueError, match="multiple of 90"):
            await engine.process_job(
                tool_id="rotate-pdf",
                input_paths=[str(input_path)],
                output_path=str(output_path),
                parameters={"angle": 45},
            )

        # Page out of bounds: page 3 on 1-page document
        with pytest.raises(ValueError, match="out of bounds"):
            await engine.process_job(
                tool_id="rotate-pdf",
                input_paths=[str(input_path)],
                output_path=str(output_path),
                parameters={"angle": 90, "pages": [3]},
            )


@pytest.mark.asyncio
async def test_standard_engine_handles_corrupt_input() -> None:
    engine = StandardPdfEngine()
    corrupt_bytes = SamplePdfFixtures.create_corrupt_pdf()

    with tempfile.TemporaryDirectory() as temp_dir:
        corrupt_path = Path(temp_dir) / "corrupt.pdf"
        output_path = Path(temp_dir) / "out.pdf"
        corrupt_path.write_bytes(corrupt_bytes)

        with pytest.raises(PdfParsingError):
            await engine.process_job(
                tool_id="rotate-pdf",
                input_paths=[str(corrupt_path)],
                output_path=str(output_path),
                parameters={"angle": 90},
            )
