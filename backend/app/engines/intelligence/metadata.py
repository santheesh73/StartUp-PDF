"""Editing the title, author, subject and keywords of a PDF."""

from dataclasses import dataclass
from datetime import UTC, datetime

import pikepdf

from app.engines.intelligence.inspector import INFORMATION, document_information
from app.engines.pdf.document import document_bytes, open_document


@dataclass
class MetadataEditResult:
    outputBytes: bytes
    previousMetadata: dict[str, str | None]
    updatedMetadata: dict[str, str | None]
    pageCount: int


class PdfMetadataService:
    SUPPORTED_EDIT_FIELDS = ("title", "author", "subject", "keywords")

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
        """Set the given values. Values that are None stay as they are."""
        updates = {"title": title, "author": author, "subject": subject, "keywords": keywords}
        with open_document(content) as pdf:
            before = document_information(pdf)
            for name, value in updates.items():
                if value is not None:
                    pdf.docinfo[INFORMATION[name]] = pikepdf.String(value)
            pdf.docinfo["/ModDate"] = pikepdf.String(datetime.now(UTC).strftime("D:%Y%m%d%H%M%SZ"))
            # Readers prefer the XML copy of these values, so both must agree
            if "/Metadata" in pdf.Root:
                with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
                    meta.load_from_docinfo(pdf.docinfo, raise_failure=False)
            data = document_bytes(pdf)
        with open_document(data) as pdf:
            return MetadataEditResult(data, before, document_information(pdf), len(pdf.pages))
