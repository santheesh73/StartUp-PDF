"""PDF Metadata Inspection & Safe Mutation Service.

Updates supported document metadata fields (/Title, /Author, /Subject, /Keywords)
without silently overwriting unrelated metadata keys or page contents.
Supports post-export reinspection to confirm changes persisted accurately.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.pdf_utils import (
    PdfStructureError,
    encode_pdf_string,
    extract_objects,
    find_catalog_id,
    parse_trailer_refs,
    serialize_pdf,
    set_dict_entry,
    validate_pdf_header,
)


@dataclass
class MetadataEditResult:
    outputBytes: bytes
    previousMetadata: dict[str, str | None]
    updatedMetadata: dict[str, str | None]
    pageCount: int


class PdfMetadataService:
    """Service for non-destructive inspection and editing of PDF /Info metadata."""

    SUPPORTED_EDIT_FIELDS = ("title", "author", "subject", "keywords")
    KEY_MAP = {
        "title": "Title",
        "author": "Author",
        "subject": "Subject",
        "keywords": "Keywords",
    }

    @classmethod
    def update_metadata(
        cls,
        content: bytes,
        *,
        title: str | None = None,
        author: str | None = None,
        subject: str | None = None,
        keywords: str | None = None,
    ) -> MetadataEditResult:
        """Inspect PDF, update specified metadata keys, serialize, and re-inspect."""
        validate_pdf_header(content)
        before_insp = PdfDocumentInspectionService.inspect(content)
        if before_insp.isEncrypted:
            raise PdfStructureError(
                "Cannot edit metadata on an encrypted PDF. Please unlock the document first."
            )

        objects = extract_objects(content)
        catalog_id = find_catalog_id(objects, content)
        trailer_refs = parse_trailer_refs(content)
        info_id = trailer_refs["info"]

        if info_id is not None and info_id in objects:
            info_gen, info_body = objects[info_id]
        else:
            max_id = max(objects.keys()) if objects else catalog_id
            info_id = max_id + 1
            info_gen = 0
            info_body = b"<< /Producer (Startup-PDF Engine) >>"

        updates = {
            "title": title,
            "author": author,
            "subject": subject,
            "keywords": keywords,
        }

        updated_body = info_body
        for field_key, val in updates.items():
            if val is not None:
                pdf_key = cls.KEY_MAP[field_key]
                updated_body = set_dict_entry(
                    updated_body, pdf_key, encode_pdf_string(val)
                )

        # Update /ModDate when metadata is explicitly modified
        now_utc = datetime.now(UTC).strftime("D:%Y%m%d%H%M%SZ")
        updated_body = set_dict_entry(updated_body, "ModDate", encode_pdf_string(now_utc))

        objects[info_id] = (info_gen, updated_body)
        output_bytes = serialize_pdf(objects, catalog_id=catalog_id, info_id=info_id)

        # Reinspect exported bytes to verify persistence and preservation
        after_insp = PdfDocumentInspectionService.inspect(output_bytes)
        if after_insp.pageCount != before_insp.pageCount:
            raise PdfStructureError(
                f"Metadata edit altered page count unexpectedly: "
                f"expected {before_insp.pageCount}, got {after_insp.pageCount}."
            )

        return MetadataEditResult(
            outputBytes=output_bytes,
            previousMetadata=before_insp.metadata,
            updatedMetadata=after_insp.metadata,
            pageCount=after_insp.pageCount,
        )
