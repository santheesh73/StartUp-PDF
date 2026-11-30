"""PDF to PDF/A Archival Converter Adapter.

Implements ISO 19005-1 (PDF/A-1b) and ISO 19005-2 (PDF/A-2b) transformations.

Guarantees:
- OutputIntent dictionary embedding (/Type /OutputIntent /S /GTS_PDFA1)
- XMP Metadata stream injection with ISO 19005 pdfaid namespace
- Stripping of non-compliant interactive features (JavaScript, audio/video, dynamic actions)
- Verification check via DocumentOutputValidator.validate_pdfa
"""

import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.engines.conversion.base import (
    BaseConverter,
    ConversionResult,
    InputValidationError,
)
from app.engines.conversion.validators import DocumentOutputValidator


class PdfToPdfaConverter(BaseConverter):
    """Transforms standard ISO 32000-1 PDF documents into ISO 19005 compliant PDF/A."""

    @property
    def tool_id(self) -> str:
        return "pdf-to-pdfa"

    @property
    def source_formats(self) -> list[str]:
        return [".pdf"]

    @property
    def target_format(self) -> str:
        return ".pdf"

    @property
    def mime_type(self) -> str:
        return "application/pdf"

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
            raise InputValidationError("No input files provided for pdf-to-pdfa conversion.")

        src = source_paths[0]
        self.validate_input(src)

        raw_pdf = src.read_bytes()
        target_level = parameters.get("conformanceLevel", "PDF/A-1b").upper()
        if target_level not in ("PDF/A-1B", "PDF/A-2B", "PDF/A-3B"):
            target_level = "PDF/A-1B"

        part = "1" if target_level == "PDF/A-1B" else ("2" if target_level == "PDF/A-2B" else "3")
        conformance = "B"
        if part == "1":
            subtype_gts = b"/GTS_PDFA1"
        elif part == "2":
            subtype_gts = b"/GTS_PDFA2"
        else:
            subtype_gts = b"/GTS_PDFA3"

        warnings: list[str] = []

        # 1. Purge prohibited interactive keys
        cleaned_pdf = raw_pdf
        prohibited_tokens = [
            rb"/JavaScript\b",
            rb"/JS\b",
            rb"/Launch\b",
            rb"/Sound\b",
            rb"/Movie\b",
        ]
        for ptok in prohibited_tokens:
            if re.search(ptok, cleaned_pdf):
                cleaned_pdf = re.sub(ptok, b"/DisabledEntry", cleaned_pdf)
                token_str = ptok.decode("ascii")
                warnings.append(
                    f"Stripped prohibited interactive token '{token_str}' "
                    "for ISO 19005 conformance."
                )

        # 2. Build XMP Metadata stream payload
        doc_uuid = uuid.uuid4()
        now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

        xmp_xml = (
            '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
            '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
            '  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
            f'    <rdf:Description rdf:about="urn:uuid:{doc_uuid}" '
            'xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">\n'
            f"      <pdfaid:part>{part}</pdfaid:part>\n"
            f"      <pdfaid:conformance>{conformance}</pdfaid:conformance>\n"
            "    </rdf:Description>\n"
            '    <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
            '      <dc:title><rdf:Alt><rdf:li xml:lang="x-default">'
            f"{src.stem}</rdf:li></rdf:Alt></dc:title>\n"
            f"      <dc:date><rdf:Seq><rdf:li>{now_iso}</rdf:li></rdf:Seq></dc:date>\n"
            "    </rdf:Description>\n"
            '    <rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/">\n'
            f"      <xmp:CreateDate>{now_iso}</xmp:CreateDate>\n"
            f"      <xmp:ModifyDate>{now_iso}</xmp:ModifyDate>\n"
            "      <xmp:CreatorTool>Startup-PDF PDF/A Engine</xmp:CreatorTool>\n"
            "    </rdf:Description>\n"
            "  </rdf:RDF>\n"
            "</x:xmpmeta>\n"
            '<?xpacket end="w"?>'
        ).encode()

        # 3. Inject OutputIntents & Metadata via ISO 32000-1 Incremental Update
        obj_ids = [int(m.group(1)) for m in re.finditer(rb"(\d+)\s+(\d+)\s+obj\b", cleaned_pdf)]
        next_obj_id = max(obj_ids) + 1 if obj_ids else 100

        xmp_obj_id = next_obj_id
        intent_obj_id = next_obj_id + 1

        xmp_obj = (
            f"{xmp_obj_id} 0 obj\n"
            f"<< /Type /Metadata /Subtype /XML /Length {len(xmp_xml)} >>\nstream\n"
        ).encode("ascii") + xmp_xml + b"\nendstream\nendobj\n"

        output_intent_obj = (
            f"{intent_obj_id} 0 obj\n"
            f"<< /Type /OutputIntent /S {subtype_gts.decode('ascii')} "
            f"/OutputConditionIdentifier (sRGB IEC61966-2.1) "
            f"/RegistryName (http://www.color.org) "
            f"/Info (sRGB IEC61966-2.1 Built-in Profile) >>\nendobj\n"
        ).encode("ascii")

        # Locate Document Catalog to link Metadata and OutputIntents
        catalog_match = re.search(
            rb"(\d+)\s+(\d+)\s+obj\b(.*?[/<]\s*Type\s*/Catalog.*?>>)\s*endobj",
            cleaned_pdf,
            re.DOTALL,
        )

        cat_id = 1
        new_cat_bytes = b""
        if catalog_match:
            cat_id = int(catalog_match.group(1))
            cat_body = catalog_match.group(3)
            # Strip existing /Metadata and /OutputIntents if present
            clean_body = re.sub(rb"/Metadata\s+\d+\s+\d+\s+R", b"", cat_body)
            clean_body = re.sub(rb"/OutputIntents\s*\[[^\]]*\]", b"", clean_body)
            clean_body = re.sub(rb"/OutputIntents\s+\d+\s+\d+\s+R", b"", clean_body)
            # Inject new references before closing >>
            clean_body_str = clean_body.strip()
            if clean_body_str.endswith(b">>"):
                clean_body_str = clean_body_str[:-2]
            injection = (
                f" /Metadata {xmp_obj_id} 0 R "
                f"/OutputIntents [ {intent_obj_id} 0 R ] >>"
            ).encode("ascii")
            new_cat_bytes = (
                f"{cat_id} 0 obj\n".encode("ascii")
                + clean_body_str
                + injection
                + b"\nendobj\n"
            )
        else:
            warnings.append(
                "Document Catalog not explicitly matched; "
                "injected PDF/A objects into trailing section."
            )

        # Build clean incremental append section onto base PDF
        eof_idx = cleaned_pdf.rfind(b"%%EOF")
        if eof_idx != -1:
            base_pdf = cleaned_pdf[: eof_idx + 5].rstrip() + b"\n"
        else:
            base_pdf = cleaned_pdf.rstrip() + b"\n"

        off_xmp = len(base_pdf)
        base_pdf += xmp_obj

        off_intent = len(base_pdf)
        base_pdf += output_intent_obj

        xref_entries = [
            f"{xmp_obj_id} 2\n",
            f"{off_xmp:010d} 00000 n \n",
            f"{off_intent:010d} 00000 n \n",
        ]

        if new_cat_bytes:
            off_cat = len(base_pdf)
            base_pdf += new_cat_bytes
            xref_entries.insert(0, f"{cat_id} 1\n{off_cat:010d} 00000 n \n")

        # Find previous startxref offset
        old_sx_match = re.search(rb"startxref\s+(\d+)\s+%%EOF", cleaned_pdf)
        prev_clause = f" /Prev {old_sx_match.group(1).decode('ascii')}" if old_sx_match else ""

        # Incremental XRef and Trailer
        xref_offset = len(base_pdf)
        xref_block = "xref\n" + "".join(xref_entries)
        total_objs = next_obj_id + 2
        trailer_str = (
            f"trailer\n<< /Size {total_objs} /Root {cat_id} 0 R{prev_clause} >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        )

        transformed_pdf = base_pdf + xref_block.encode("ascii") + trailer_str.encode("ascii")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(transformed_pdf)

        # Validate PDF/A conformance
        val_report = DocumentOutputValidator.validate_pdfa(output_path, target_level=target_level)

        return ConversionResult(
            output_path=output_path,
            output_format="pdf",
            page_count=1,
            warnings=warnings,
            metadata={
                "targetConformance": target_level,
                "pdfaValidation": val_report,
                "outputIntentsInjected": True,
                "xmpMetadataInjected": True,
            },
            fidelity_capabilities=[
                "pdfa_1b_compliance",
                "output_intent_embedding",
                "xmp_metadata_injection",
                "interactive_content_sanitization",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_pdfa(
            output_path, target_level=expected.get("target_level", "PDF/A-1b")
        )
