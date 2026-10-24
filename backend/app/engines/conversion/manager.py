"""Central Conversion Registry and Dispatch Manager.

Coordinates document converters, input inspection, output validation,
and fidelity reporting across all supported format transformation paths.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.engines.conversion.base import BaseConverter, ConversionError, ConversionResult
from app.engines.conversion.docx_pdf import PdfToWordConverter, WordToPdfConverter
from app.engines.conversion.html_pdf import HtmlToPdfConverter
from app.engines.conversion.image_pdf import JpgToPdfConverter
from app.engines.conversion.pdf_markdown import PdfToMarkdownConverter
from app.engines.conversion.pdf_pdfa import PdfToPdfaConverter
from app.engines.conversion.pptx_pdf import PdfToPowerPointConverter, PowerPointToPdfConverter
from app.engines.conversion.xlsx_pdf import ExcelToPdfConverter, PdfToExcelConverter


class ConversionManager:
    """Registry coordinating format conversion engines and adapters."""

    def __init__(self) -> None:
        self._converters: dict[str, BaseConverter] = {}
        self._register_default_converters()

    def _register(self, converter: BaseConverter) -> None:
        self._converters[converter.tool_id] = converter

    def _register_default_converters(self) -> None:
        # Image converters
        self._register(JpgToPdfConverter())

        # Office to PDF
        self._register(WordToPdfConverter())
        self._register(PowerPointToPdfConverter())
        self._register(ExcelToPdfConverter())
        self._register(HtmlToPdfConverter())

        # PDF to Formats
        self._register(PdfToWordConverter())
        self._register(PdfToPowerPointConverter())
        self._register(PdfToExcelConverter())
        self._register(PdfToMarkdownConverter())

        # Security & Long-Term Archival
        self._register(PdfToPdfaConverter())

    def supports_tool(self, tool_id: str) -> bool:
        """Return True if tool is handled by registered conversion engines."""
        return tool_id in self._converters

    def get_converter(self, tool_id: str) -> BaseConverter | None:
        return self._converters.get(tool_id)

    def get_output_extension(self, tool_id: str) -> str:
        converter = self._converters.get(tool_id)
        if converter:
            return converter.target_format
        return ".pdf"

    def get_mime_type(self, tool_id: str) -> str:
        converter = self._converters.get(tool_id)
        if converter:
            return converter.mime_type
        return "application/pdf"

    async def execute_conversion(
        self,
        tool_id: str,
        input_paths: Sequence[str | Path],
        output_path: str | Path,
        parameters: dict[str, Any],
    ) -> ConversionResult:
        """Dispatch conversion to target converter with validation and safety bounds."""
        converter = self._converters.get(tool_id)
        if not converter:
            raise ConversionError(f"No registered converter for tool ID '{tool_id}'.")

        sources = [Path(p) for p in input_paths]
        out_p = Path(output_path)

        return await converter.convert(
            source_paths=sources,
            output_path=out_p,
            parameters=parameters,
        )


# Global singleton instance
conversion_manager = ConversionManager()
