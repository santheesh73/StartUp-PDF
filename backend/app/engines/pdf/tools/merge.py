"""Merge PDF."""

from pathlib import Path
from typing import Any

from pikepdf import Pdf

from app.core.config import settings
from app.engines.pdf.document import (
    InvalidParameters,
    ToolError,
    open_document,
    save_document,
)


def merge(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    if len(inputs) < 2:
        raise InvalidParameters("Merge PDF requires at least 2 PDF files.")
    sources: list[Pdf] = []
    warnings: list[str] = []
    try:
        merged = Pdf.new()
        counts = []
        for path in inputs:
            source = open_document(path)
            sources.append(source)
            counts.append(len(source.pages))
            if sum(counts) > settings.MAX_PAGES_PER_JOB:
                raise ToolError(
                    f"The files have more than {settings.MAX_PAGES_PER_JOB} pages together.",
                    "TOO_MANY_PAGES",
                )
            copied = merged.add_pages_from(source)
            if copied.renamed_fields:
                warnings.append("Some form fields were renamed because the names repeat.")
            if "/StructTreeRoot" in source.Root:
                warnings.append("Accessibility tags are not kept when files are merged.")
        for page in merged.pages:
            if "/StructParents" in page.obj:
                del page.obj["/StructParents"]
        save_document(merged, output)
    finally:
        for source in sources:
            source.close()
    return {
        "sourceCount": len(inputs),
        "pageCount": sum(counts),
        "sourcePageCounts": counts,
        "warnings": sorted(set(warnings)),
    }
