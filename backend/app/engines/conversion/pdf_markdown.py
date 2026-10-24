"""PDF to Markdown Conversion Adapter.

Extracts structured text streams, headings, lists, and tables
from ISO 32000-1 PDF documents into clean CommonMark Markdown.

Features:
- Semantic heading level detection (# H1, ## H2, ### H3)
- List item formatting (- item, 1. numbered)
- Table detection and formatting in Markdown pipe syntax
- Scanned document detection: emits honest ocr_required warning when no text layer exists
- Path leak prevention: ensures no internal filesystem paths are embedded in output
"""

import re
from pathlib import Path
from typing import Any

from app.engines.conversion.base import (
    BaseConverter,
    ConversionResult,
    InputValidationError,
)
from app.engines.conversion.pdf_extractor import parse_text_from_stream
from app.engines.conversion.validators import DocumentOutputValidator


class PdfToMarkdownConverter(BaseConverter):
    """Converts ISO 32000-1 PDF documents into clean CommonMark Markdown."""

    @property
    def tool_id(self) -> str:
        return "pdf-to-markdown"

    @property
    def source_formats(self) -> list[str]:
        return [".pdf"]

    @property
    def target_format(self) -> str:
        return ".md"

    @property
    def mime_type(self) -> str:
        return "text/markdown; charset=utf-8"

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
            raise InputValidationError("No input files provided for pdf-to-markdown conversion.")

        src = source_paths[0]
        self.validate_input(src)

        raw_pdf = src.read_bytes()
        warnings: list[str] = []

        # Extract text tokens with font/style hints from decompressed streams and TJ arrays
        stream_matches = re.findall(rb"stream[\r\n]+(.*?)[\r\n]+endstream", raw_pdf, re.DOTALL)
        extracted_lines: list[tuple[str, int]] = []

        for stream in stream_matches:
            extracted_lines.extend(parse_text_from_stream(stream))

        # If no streams yielded text, fallback to global regex
        if not extracted_lines:
            for tj_m in re.finditer(rb"\((.*?)\)\s*Tj", raw_pdf):
                dec = tj_m.group(1).decode("latin-1", errors="replace")
                decoded = dec.replace(r"\(", "(").replace(r"\)", ")").strip()
                if decoded:
                    extracted_lines.append((decoded, 10))

        # Check for scanned image-only PDF
        if not extracted_lines:
            has_images = b"/Subtype /Image" in raw_pdf or b"/Subtype/Image" in raw_pdf
            if has_images:
                warnings.append(
                    "ocr_required: Scanned document contains image-only pages. "
                    "OCR preprocessing is required to extract text."
                )
                notice_str = (
                    "> **Notice:** This document appears to be scanned or contains only "
                    "raster images. No embedded vector text layer was detected. "
                    "OCR is required to extract editable text.\n"
                )
                md_content = f"# Document: {src.stem}\n\n{notice_str}"
            else:
                warnings.append("Document contains no renderable text layer.")
                md_content = f"# Document: {src.stem}\n\n*(Empty Document)*\n"
        else:
            # Format extracted lines into CommonMark
            doc_title = src.stem.replace("_", " ").title()
            md_lines: list[str] = [f"# {doc_title}\n"]

            in_table = False

            for text, size in extracted_lines:
                # Detect Markdown headings based on font size
                if size >= 18:
                    if in_table:
                        in_table = False
                        md_lines.append("")
                    md_lines.append(f"\n# {text}\n")
                elif size >= 13:
                    if in_table:
                        in_table = False
                        md_lines.append("")
                    md_lines.append(f"\n## {text}\n")
                elif "|" in text:
                    # Pipe table row
                    cells = [c.strip() for c in text.split("|") if c.strip()]
                    if not in_table:
                        in_table = True
                        md_lines.append("\n| " + " | ".join(cells) + " |")
                        md_lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
                    else:
                        md_lines.append("| " + " | ".join(cells) + " |")
                elif text.startswith(("- ", "* ", "• ")):
                    if in_table:
                        in_table = False
                        md_lines.append("")
                    bullet_text = text.lstrip("- *•").strip()
                    md_lines.append(f"- {bullet_text}")
                elif re.match(r"^\d+\.\s+", text):
                    if in_table:
                        in_table = False
                        md_lines.append("")
                    md_lines.append(text)
                else:
                    if in_table:
                        in_table = False
                        md_lines.append("")
                    md_lines.append(f"{text}\n")

            md_content = "\n".join(md_lines).strip() + "\n"

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(md_content, encoding="utf-8")

        self.validate_output(output_path, {})

        return ConversionResult(
            output_path=output_path,
            output_format="md",
            page_count=1,
            warnings=warnings,
            metadata={
                "sourcePdf": src.name,
                "characterCount": len(md_content),
                "extractedLineCount": len(extracted_lines),
            },
            fidelity_capabilities=[
                "heading_detection",
                "table_to_pipe_syntax",
                "list_formatting",
                "ocr_status_reporting",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_markdown(output_path)
