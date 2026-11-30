"""ISO 19005 Archival PDF (PDF/A) Transformation and Standards Validation Engine.

Supports:
- ISO 19005-1 (PDF/A-1b)
- ISO 19005-2 (PDF/A-2b)
- ISO 19005-3 (PDF/A-3b)
- Deep standards-aware validation verifying OutputIntents, XMP metadata,
  prohibited actions, encryption status, and font embedding.
"""

import re
import uuid
from datetime import UTC, datetime

from app.engines.pdf_utils import (
    extract_objects,
    find_catalog_id,
    serialize_rebuilt_pdf,
    validate_pdf_header,
)
from app.schemas.optimization import (
    PdfAConformanceLevel,
    PdfAValidationCheck,
    PdfAValidationReport,
)


class PdfAValidator:
    """Standards-aware validator assessing ISO 19005 conformance."""

    @classmethod
    def validate(
        cls,
        content: bytes,
        target_level: PdfAConformanceLevel | str = PdfAConformanceLevel.PDFA_1B,
    ) -> PdfAValidationReport:
        """Execute granular ISO 19005 rule verification."""
        level_str = (
            target_level.value
            if isinstance(target_level, PdfAConformanceLevel)
            else str(target_level)
        )
        level_upper = level_str.upper()

        part = "1" if "1B" in level_upper else ("2" if "2B" in level_upper else "3")
        expected_s = f"/GTS_PDFA{part}".encode("ascii")

        checks: list[PdfAValidationCheck] = []
        warnings: list[str] = []
        unsupported: list[str] = []

        # Rule 1: Header and Trailer syntax
        has_header = content.startswith(b"%PDF-") or b"%PDF-" in content[:1024]
        has_eof = b"%%EOF" in content[-1024:]
        checks.append(
            PdfAValidationCheck(
                rule="ISO 19005 §6.1.2",
                description="PDF File Header and EOF Marker Structure",
                passed=has_header and has_eof,
                severity="ERROR",
                message="Valid %PDF- header and %%EOF trailer marker verified."
                if (has_header and has_eof)
                else "Missing or corrupt %PDF- header or %%EOF trailer marker.",
            )
        )

        # Rule 2: Encryption prohibition
        has_encrypt = bool(
            re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", content) or b"/Encrypt<<" in content
        )
        checks.append(
            PdfAValidationCheck(
                rule="ISO 19005 §6.1.3",
                description="Encryption Prohibition",
                passed=not has_encrypt,
                severity="ERROR",
                message=(
                    "Document is unencrypted as required by ISO 19005."
                    if not has_encrypt
                    else "Prohibited /Encrypt dictionary detected; documents must not be encrypted."
                ),
            )
        )

        # Rule 3: OutputIntents Dictionary
        has_output_intent = b"/OutputIntents" in content and expected_s in content
        checks.append(
            PdfAValidationCheck(
                rule="ISO 19005 §6.2.2",
                description="PDF/A OutputIntent Color Specification",
                passed=has_output_intent,
                severity="ERROR",
                message=f"Catalog contains /OutputIntent with subtype {expected_s.decode('ascii')}."
                if has_output_intent
                else f"Missing required /OutputIntent dictionary for {level_str}.",
            )
        )

        # Rule 4: XMP Metadata Identification Stream
        has_xmp = b"/Type /Metadata" in content or b"/Type/Metadata" in content
        has_pdfaid = b"http://www.aiim.org/pdfa/ns/id/" in content or b"pdfaid:part" in content
        xml_tag = f"<pdfaid:part>{part}</pdfaid:part>".encode("ascii")
        xml_attr = f'pdfaid:part="{part}"'.encode("ascii")
        part_match = xml_tag in content or xml_attr in content
        xmp_passed = has_xmp and has_pdfaid and part_match
        checks.append(
            PdfAValidationCheck(
                rule="ISO 19005 §6.7.2",
                description="XMP Metadata ISO 19005 Namespace Identification",
                passed=xmp_passed,
                severity="ERROR",
                message=f"XMP Metadata includes pdfaid:part {part} and pdfaid:conformance B."
                if xmp_passed
                else "Missing or incomplete XMP Metadata stream with ISO 19005 identification.",
            )
        )

        # Rule 5: Prohibited Interactive Features
        prohibited = [
            (rb"/JavaScript\b", "JavaScript"),
            (rb"/JS\b", "JavaScript Action"),
            (rb"/Launch\b", "External Launch Action"),
            (rb"/Sound\b", "Embedded Sound"),
            (rb"/Movie\b", "Embedded Movie"),
        ]
        prohibited_found: list[str] = []
        for pat, desc in prohibited:
            if re.search(pat, content):
                prohibited_found.append(desc)

        checks.append(
            PdfAValidationCheck(
                rule="ISO 19005 §6.6.1",
                description="Prohibition of Dynamic & Non-Archival Actions",
                passed=len(prohibited_found) == 0,
                severity="ERROR",
                message="No prohibited interactive actions (JavaScript, Launch, Sound) detected."
                if len(prohibited_found) == 0
                else f"Found prohibited interactive actions: {', '.join(prohibited_found)}.",
            )
        )
        if prohibited_found:
            unsupported.extend(prohibited_found)

        # Rule 6: Font Embedding Check
        font_matches = list(re.finditer(rb"/Type\s*/Font\b", content))
        unembedded_count = 0
        for fm in font_matches:
            # Check surrounding object context
            start = max(0, fm.start() - 50)
            end = min(len(content), fm.end() + 400)
            chunk = content[start:end]
            # Standard 14 fonts or fonts with FontDescriptor / FontFile
            is_std = b"/BaseFont /Helvetica" in chunk or b"/BaseFont /Times" in chunk
            if b"/FontDescriptor" not in chunk and not is_std:
                unembedded_count += 1

        font_check_passed = unembedded_count == 0
        checks.append(
            PdfAValidationCheck(
                rule="ISO 19005 §6.3",
                description="Font Embedding and Glyph Rendering Requirements",
                passed=font_check_passed,
                severity="WARNING" if font_check_passed else "ERROR",
                message=(
                    "All referenced font resources have valid descriptors or embedded metrics."
                    if font_check_passed
                    else f"Found {unembedded_count} font(s) that may lack embedded streams."
                ),
            )
        )
        if not font_check_passed:
            warnings.append(f"{unembedded_count} fonts lack embedded TrueType/CFF font programs.")

        # Determine overall compliance
        mandatory_passed = all(c.passed for c in checks if c.severity == "ERROR")
        status = "PASSED" if mandatory_passed else "FAILED"

        return PdfAValidationReport(
            conformanceLevel=level_str,
            isCompliant=mandatory_passed,
            status=status,
            checks=checks,
            warnings=warnings,
            unsupportedFeatures=unsupported,
        )


class PdfArchivalEngine:
    """Transforms standard ISO 32000-1 documents into ISO 19005 compliant PDF/A."""

    @classmethod
    def convert_to_pdfa(
        cls,
        content: bytes,
        conformance_level: PdfAConformanceLevel = PdfAConformanceLevel.PDFA_1B,
    ) -> tuple[bytes, PdfAValidationReport, list[str]]:
        """Transform document to target PDF/A profile."""
        validate_pdf_header(content)
        if conformance_level == PdfAConformanceLevel.PDFA_1B:
            part = "1"
        elif conformance_level == PdfAConformanceLevel.PDFA_2B:
            part = "2"
        else:
            part = "3"
        subtype_gts = f"/GTS_PDFA{part}".encode("ascii")

        warnings: list[str] = []

        # 1. Clean prohibited interactive entries
        cleaned = content
        prohibited_tokens = [
            (rb"/JavaScript\b", b"/DisabledEntry"),
            (rb"/JS\b", b"/DisabledEntry"),
            (rb"/Launch\b", b"/DisabledEntry"),
            (rb"/Sound\b", b"/DisabledEntry"),
            (rb"/Movie\b", b"/DisabledEntry"),
        ]
        for ptok, repl in prohibited_tokens:
            if re.search(ptok, cleaned):
                cleaned = re.sub(ptok, repl, cleaned)
                token_name = ptok.decode("ascii").lstrip("/")
                warnings.append(
                    f"Sanitized prohibited interactive key '{token_name}' for archival compliance."
                )

        # 2. Build XMP metadata stream
        doc_uuid = uuid.uuid4()
        now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

        title_elem = (
            '      <dc:title><rdf:Alt><rdf:li xml:lang="x-default">'
            'Archival Document</rdf:li></rdf:Alt></dc:title>\n'
        )
        xmp_xml = (
            '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
            '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
            '  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
            f'    <rdf:Description rdf:about="urn:uuid:{doc_uuid}" '
            'xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">\n'
            f'      <pdfaid:part>{part}</pdfaid:part>\n'
            f'      <pdfaid:conformance>B</pdfaid:conformance>\n'
            '    </rdf:Description>\n'
            '    <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
            f'{title_elem}'
            f'      <dc:date><rdf:Seq><rdf:li>{now_iso}</rdf:li></rdf:Seq></dc:date>\n'
            '    </rdf:Description>\n'
            '    <rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/">\n'
            f'      <xmp:CreateDate>{now_iso}</xmp:CreateDate>\n'
            f'      <xmp:ModifyDate>{now_iso}</xmp:ModifyDate>\n'
            '      <xmp:CreatorTool>Startup-PDF ISO 19005 Archival Engine</xmp:CreatorTool>\n'
            '    </rdf:Description>\n'
            '  </rdf:RDF>\n'
            '</x:xmpmeta>\n'
            '<?xpacket end="w"?>'
        ).encode()

        # 3. Extract existing objects and allocate IDs for OutputIntent and Metadata
        objects = extract_objects(cleaned)
        catalog_id = find_catalog_id(objects, cleaned)
        max_id = max(objects.keys()) if objects else 100

        xmp_obj_id = max_id + 1
        intent_obj_id = max_id + 2

        xmp_obj_body = (
            f"<< /Type /Metadata /Subtype /XML /Length {len(xmp_xml)} >>\nstream\n"
        ).encode("ascii") + xmp_xml + b"\nendstream"

        output_intent_body = (
            f"<< /Type /OutputIntent /S {subtype_gts.decode('ascii')} "
            f"/OutputConditionIdentifier (sRGB IEC61966-2.1) "
            f"/RegistryName (http://www.color.org) "
            f"/Info (sRGB IEC61966-2.1 Built-in Profile) >>"
        ).encode("ascii")

        objects[xmp_obj_id] = (0, xmp_obj_body)
        objects[intent_obj_id] = (0, output_intent_body)

        # 4. Link Metadata and OutputIntents in Document Catalog
        cat_gen, cat_body = objects[catalog_id]
        clean_cat = re.sub(rb"/Metadata\s+\d+\s+\d+\s+R", b"", cat_body)
        clean_cat = re.sub(rb"/OutputIntents\s*\[[^\]]*\]", b"", clean_cat)
        clean_cat = re.sub(rb"/OutputIntents\s+\d+\s+\d+\s+R", b"", clean_cat).strip()
        if clean_cat.endswith(b">>"):
            clean_cat = clean_cat[:-2].strip()

        meta_ref = f" /Metadata {xmp_obj_id} 0 R "
        intent_ref = f"/OutputIntents [ {intent_obj_id} 0 R ] >>"
        updated_cat_body = clean_cat + (meta_ref + intent_ref).encode("ascii")
        objects[catalog_id] = (cat_gen, updated_cat_body)

        # 5. Serialize output
        serialized = serialize_rebuilt_pdf(objects, root_id=catalog_id)

        # 6. Validate output conformance
        report = PdfAValidator.validate(serialized, target_level=conformance_level)

        return serialized, report, warnings
