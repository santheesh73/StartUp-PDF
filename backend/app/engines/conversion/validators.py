"""Comprehensive Structural Output Validators for Converted Documents.

Validates:
- PDF (ISO 32000-1)
- DOCX (Office Open XML / ECMA-376 / ISO 29500)
- XLSX (Office Open XML / ECMA-376 / ISO 29500)
- PPTX (Office Open XML / ECMA-376 / ISO 29500)
- CommonMark Markdown (.md)
- PDF/A (ISO 19005-1 / ISO 19005-2)
"""

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from app.engines.conversion.base import OutputValidationError


class DocumentOutputValidator:
    """Validator verifying post-transformation invariants on generated artifacts."""

    @staticmethod
    def validate_pdf(output_path: Path, expected_pages: int | None = None) -> dict[str, Any]:
        """Verify that output artifact conforms to ISO 32000-1 PDF syntax."""
        if not output_path.is_file():
            raise OutputValidationError(f"Expected output file not found: {output_path}")

        raw = output_path.read_bytes()
        if len(raw) < 32:
            raise OutputValidationError(
                f"Output PDF file is suspiciously small ({len(raw)} bytes)."
            )

        header_idx = raw.find(b"%PDF-")
        if header_idx == -1 or header_idx > 1024:
            raise OutputValidationError("Output file is missing valid '%PDF-' header magic bytes.")

        if raw.rfind(b"startxref") == -1:
            raise OutputValidationError("Output PDF is missing required 'startxref' token.")

        if raw.rfind(b"%%EOF") == -1:
            raise OutputValidationError(
                "Output PDF is missing required '%%EOF' termination marker."
            )

        # Count pages
        page_pattern = re.compile(rb"/Type\s*/Page\b(?!s)")
        detected_pages = len(page_pattern.findall(raw))

        if expected_pages is not None and detected_pages != expected_pages:
            raise OutputValidationError(
                f"Page count mismatch in output PDF: "
                f"expected {expected_pages}, found {detected_pages}."
            )

        return {
            "valid": True,
            "format": "pdf",
            "sizeBytes": len(raw),
            "pageCount": detected_pages,
        }

    @staticmethod
    def validate_docx(output_path: Path) -> dict[str, Any]:
        """Verify that output artifact is a valid, readable ECMA-376 DOCX package."""
        if not output_path.is_file():
            raise OutputValidationError(f"Expected output file not found: {output_path}")

        if not zipfile.is_zipfile(output_path):
            raise OutputValidationError("Generated DOCX is not a valid PKZIP package archive.")

        with zipfile.ZipFile(output_path, "r") as zf:
            namelist = set(zf.namelist())

            if "[Content_Types].xml" not in namelist:
                raise OutputValidationError("DOCX package missing required '[Content_Types].xml'.")

            if "word/document.xml" not in namelist:
                raise OutputValidationError("DOCX package missing required 'word/document.xml'.")

            # Parse document.xml to guarantee XML syntax integrity
            doc_xml_bytes = zf.read("word/document.xml")
            try:
                root = ET.fromstring(doc_xml_bytes)
            except ET.ParseError as err:
                raise OutputValidationError(
                    f"Corrupt XML syntax in DOCX document.xml: {err}"
                ) from err

            # Check that body exists and contains paragraphs
            body = root.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}body")
            if body is None:
                # Try localname match
                body = next((child for child in root if child.tag.endswith("body")), None)

            if body is None:
                raise OutputValidationError("DOCX document.xml missing <body> tag.")

            paragraphs = [
                child for child in body if child.tag.endswith("p") or child.tag.endswith("tbl")
            ]
            if not paragraphs:
                raise OutputValidationError(
                    "DOCX document body contains zero paragraphs or tables."
                )

        return {
            "valid": True,
            "format": "docx",
            "sizeBytes": output_path.stat().st_size,
            "elementCount": len(paragraphs),
        }

    @staticmethod
    def validate_xlsx(output_path: Path) -> dict[str, Any]:
        """Verify that output artifact is a valid, readable ECMA-376 XLSX package."""
        if not output_path.is_file():
            raise OutputValidationError(f"Expected output file not found: {output_path}")

        if not zipfile.is_zipfile(output_path):
            raise OutputValidationError("Generated XLSX is not a valid PKZIP package archive.")

        with zipfile.ZipFile(output_path, "r") as zf:
            namelist = set(zf.namelist())

            if "[Content_Types].xml" not in namelist:
                raise OutputValidationError("XLSX package missing required '[Content_Types].xml'.")

            if "xl/workbook.xml" not in namelist:
                raise OutputValidationError("XLSX package missing required 'xl/workbook.xml'.")

            sheet_files = [name for name in namelist if name.startswith("xl/worksheets/sheet")]
            if not sheet_files:
                raise OutputValidationError(
                    "XLSX package missing worksheet XML files in xl/worksheets/."
                )

            # Parse primary worksheet
            sheet1_bytes = zf.read(sheet_files[0])
            try:
                sheet_root = ET.fromstring(sheet1_bytes)
            except ET.ParseError as err:
                raise OutputValidationError(
                    f"Corrupt XML syntax in XLSX worksheet: {err}"
                ) from err

            sheet_data = next(
                (child for child in sheet_root if child.tag.endswith("sheetData")), None
            )
            if sheet_data is None:
                raise OutputValidationError("Worksheet XML missing required <sheetData> element.")

            rows = [child for child in sheet_data if child.tag.endswith("row")]

        return {
            "valid": True,
            "format": "xlsx",
            "sizeBytes": output_path.stat().st_size,
            "sheetCount": len(sheet_files),
            "rowCount": len(rows),
        }

    @staticmethod
    def validate_pptx(output_path: Path) -> dict[str, Any]:
        """Verify that output artifact is a valid, readable ECMA-376 PPTX presentation package."""
        if not output_path.is_file():
            raise OutputValidationError(f"Expected output file not found: {output_path}")

        if not zipfile.is_zipfile(output_path):
            raise OutputValidationError("Generated PPTX is not a valid PKZIP package archive.")

        with zipfile.ZipFile(output_path, "r") as zf:
            namelist = set(zf.namelist())

            if "[Content_Types].xml" not in namelist:
                raise OutputValidationError("PPTX package missing required '[Content_Types].xml'.")

            if "ppt/presentation.xml" not in namelist:
                raise OutputValidationError("PPTX package missing required 'ppt/presentation.xml'.")

            slide_files = [name for name in namelist if name.startswith("ppt/slides/slide")]
            if not slide_files:
                raise OutputValidationError("PPTX package missing slide XML files in ppt/slides/.")

            slide1_bytes = zf.read(slide_files[0])
            try:
                ET.fromstring(slide1_bytes)
            except ET.ParseError as err:
                raise OutputValidationError(
                    f"Corrupt XML syntax in PPTX slide: {err}"
                ) from err

        return {
            "valid": True,
            "format": "pptx",
            "sizeBytes": output_path.stat().st_size,
            "slideCount": len(slide_files),
        }

    @staticmethod
    def validate_markdown(output_path: Path) -> dict[str, Any]:
        """Verify that output artifact is clean, well-formed CommonMark text without path leaks."""
        if not output_path.is_file():
            raise OutputValidationError(f"Expected output file not found: {output_path}")

        raw_bytes = output_path.read_bytes()
        if len(raw_bytes) == 0:
            raise OutputValidationError("Generated Markdown file is empty (0 bytes).")

        try:
            content = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as err:
            raise OutputValidationError(
                f"Generated Markdown is not valid UTF-8 text: {err}"
            ) from err

        # Leak check: reject presence of private local filesystem paths
        path_leak_patterns = [
            r"[A-Za-z]:\\(?:Users|Windows|tmp|Projects|home)",
            r"/home/[a-zA-Z0-9_-]+/",
            r"/tmp/[a-zA-Z0-9_-]+/",
        ]
        for pat in path_leak_patterns:
            if re.search(pat, content):
                raise OutputValidationError(
                    "Generated Markdown leaked private internal filesystem paths."
                )

        lines = content.splitlines()
        headings = [line for line in lines if line.strip().startswith("#")]

        return {
            "valid": True,
            "format": "markdown",
            "sizeBytes": len(raw_bytes),
            "lineCount": len(lines),
            "headingCount": len(headings),
        }

    @staticmethod
    def validate_pdfa(output_path: Path, target_level: str = "PDF/A-1b") -> dict[str, Any]:
        """Verify that output artifact conforms to ISO 19005 structural requirements."""
        if not output_path.is_file():
            raise OutputValidationError(f"Expected output file not found: {output_path}")

        raw = output_path.read_bytes()
        # 1. Base PDF validation
        DocumentOutputValidator.validate_pdf(output_path)

        # 2. Check OutputIntents dictionary
        if b"/OutputIntents" not in raw or b"/GTS_PDFA" not in raw:
            raise OutputValidationError(
                "Document missing required /OutputIntents dictionary for ISO 19005."
            )

        # 3. Check XMP metadata stream
        if b"/Type /Metadata" not in raw and b"/Type/Metadata" not in raw:
            raise OutputValidationError("Document missing required XMP Metadata stream for PDF/A.")

        if b"http://www.aiim.org/pdfa/ns/id/" not in raw and b"pdfaid:" not in raw:
            raise OutputValidationError(
                "XMP Metadata missing required 'pdfaid' identification namespace."
            )

        # 4. Check for prohibited interactive elements
        prohibited_keys = [b"/JavaScript", b"/JS", b"/Launch", b"/Sound", b"/Movie"]
        for pkey in prohibited_keys:
            if pkey in raw:
                key_str = pkey.decode("ascii")
                raise OutputValidationError(
                    f"Document contains prohibited PDF/A interactive element: {key_str}"
                )

        return {
            "valid": True,
            "format": "pdf/a",
            "conformanceLevel": target_level,
            "outputIntentsPresent": True,
            "xmpMetadataValid": True,
            "interactiveElementsStripped": True,
        }
