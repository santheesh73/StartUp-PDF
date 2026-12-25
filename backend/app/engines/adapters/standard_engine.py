"""The server engine: runs the tool functions listed in the registry."""

from pathlib import Path
from typing import Any

from app.engines.interfaces.engine import BackendPdfEngine
from app.engines.pdf.document import InvalidPdf, ToolError, open_document
from app.engines.pdf.pages import parse_pages, rotation
from app.engines.pdf.registry import TOOLS, check_settings

PdfParsingError = InvalidPdf
SEVERAL_FILES = {"merge-pdf", "compare-pdf", "jpg-to-pdf", "scan-to-pdf"}
# These tools keep signatures or report on them themselves
SIGNATURE_AWARE = {"sign-pdf", "compare-pdf", "compress-pdf", "pdf-to-pdfa", "redact-pdf"}


class StandardPdfEngine(BackendPdfEngine):
    SUPPORTED_TOOLS = frozenset(TOOLS)

    @property
    def name(self) -> str:
        return "Startup-PDF engine (pikepdf and PDFium)"

    @property
    def is_available(self) -> bool:
        return True

    def supports_tool(self, tool_id: str) -> bool:
        return tool_id in TOOLS

    def run(
        self, tool_id: str, inputs: list[Path], output: Path, parameters: dict[str, Any]
    ) -> dict[str, Any]:
        """Run a tool in this process. Raises ToolError if it cannot do its job."""
        if tool_id not in TOOLS:
            raise ValueError(f"Unsupported tool operation: {tool_id}")
        if not inputs:
            raise ValueError("At least one input file is required.")
        if len(inputs) > 1 and tool_id not in SEVERAL_FILES:
            raise ToolError("This tool takes exactly one file.", "TOO_MANY_FILES")
        check_settings(tool_id, parameters)
        result = TOOLS[tool_id](inputs, output, parameters)
        if (
            result.get("outputFormat", "pdf") == "pdf"
            and tool_id not in SIGNATURE_AWARE
            and any(b"/ByteRange" in path.read_bytes() for path in inputs)
        ):
            result["warnings"] = [
                *result.get("warnings", []),
                "The digital signature of the original does not apply to the new file.",
            ]
        return {
            "toolId": tool_id, "outputFormat": "pdf", "engine": self.name,
            "outputSizeBytes": output.stat().st_size, **result,
        }

    async def process_job(
        self,
        tool_id: str,
        input_paths: list[str],
        output_path: str,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        return self.run(tool_id, [Path(p) for p in input_paths], Path(output_path), parameters)

    def inspect_pdf(self, content: bytes) -> dict[str, Any]:
        with open_document(content, allow_encrypted=True, allow_damaged=True) as pdf:
            return {
                "version": f"%PDF-{pdf.pdf_version}",
                "pageCount": len(pdf.pages),
                "pageObjectIds": [page.obj.objgen[0] for page in pdf.pages],
                "pageRotations": [rotation(page) for page in pdf.pages],
                "isEncrypted": pdf.is_encrypted,
            }

    @staticmethod
    def _parse_page_selection(value: object, page_count: int) -> list[int]:
        return parse_pages(value, page_count)
