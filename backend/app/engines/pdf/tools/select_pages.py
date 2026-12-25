"""Split PDF, Extract Pages, Remove Pages and Organize Pages."""

import re
import zipfile
from pathlib import Path
from typing import Any

from app.engines.pdf.document import (
    InvalidParameters,
    document_bytes,
    open_document,
    save_document,
)
from app.engines.pdf.pages import parse_pages, parse_ranges
from app.engines.pdf.purge import purge_pages


def _keep(source: Path, keep: list[int]) -> bytes:
    with open_document(source) as pdf:
        kept = set(keep)
        purge_pages(pdf, [i for i in range(len(pdf.pages)) if i not in kept])
        return document_bytes(pdf)


def _label(indices: list[int]) -> str:
    first, last = indices[0] + 1, indices[-1] + 1
    return str(first) if first == last else f"{first}-{last}"


def split(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    source = inputs[0]
    with open_document(source) as pdf:
        total = len(pdf.pages)
    groups = parse_ranges(parameters.get("ranges") or parameters.get("pages"), total)
    if len(groups) > total and len(groups) > 100:
        raise InvalidParameters("Too many page ranges.")
    result = {
        "originalPageCount": total,
        "fileCount": len(groups),
        "ranges": [_label(g) for g in groups],
        "outputPageCount": sum(len(g) for g in groups),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    if len(groups) == 1:
        output.write_bytes(_keep(source, groups[0]))
        return {**result, "pageCount": len(groups[0])}
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for i, group in enumerate(groups, start=1):
            archive.writestr(f"{i:03d}_pages_{_label(group)}.pdf", _keep(source, group))
    return {**result, "outputFormat": "zip"}


def extract(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    if not parameters.get("pages"):
        raise InvalidParameters("Missing 'pages' parameter: choose the pages to extract.")
    with open_document(inputs[0]) as pdf:
        total = len(pdf.pages)
        chosen = parse_pages(parameters["pages"], total)
        if not chosen:
            raise InvalidParameters("Choose at least one page to extract.")
        purge_pages(pdf, [i for i in range(total) if i not in set(chosen)])
        save_document(pdf, output)
    return {"pageCount": len(chosen), "extractedPages": [i + 1 for i in chosen]}


def remove(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    if not parameters.get("pages"):
        raise InvalidParameters("Missing 'pages' parameter: choose the pages to remove.")
    with open_document(inputs[0]) as pdf:
        total = len(pdf.pages)
        chosen = parse_pages(parameters["pages"], total)
        if not chosen:
            raise InvalidParameters("Choose at least one page to remove.")
        if len(chosen) >= total:
            raise InvalidParameters("Cannot remove all pages. At least one must remain.")
        purge_pages(pdf, chosen)
        save_document(pdf, output)
    return {"pageCount": total - len(chosen), "removedPages": [i + 1 for i in chosen]}


def organize(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    raw = parameters.get("order") or parameters.get("pages")
    if isinstance(raw, str):
        raw = [part for part in re.split(r"[,;\s]+", raw.strip()) if part]
    if not isinstance(raw, (list, tuple)) or not raw:
        raise InvalidParameters("Missing 'order' parameter: list all pages in the new order.")
    try:
        order = [int(part) for part in raw]
    except (TypeError, ValueError) as err:
        raise InvalidParameters("The page order must contain only page numbers.") from err
    with open_document(inputs[0]) as pdf:
        total = len(pdf.pages)
        if sorted(order) != list(range(1, total + 1)):
            raise InvalidParameters(
                f"Invalid permutation: list each page from 1 to {total} exactly once."
            )
        pages = [pdf.pages[n - 1] for n in order]
        # Page labels belong to positions, not pages, so they would name the wrong pages
        if order != sorted(order) and "/PageLabels" in pdf.Root:
            del pdf.Root["/PageLabels"]
        for page in pages:
            pdf.pages.append(page)
        for _ in range(total):
            del pdf.pages[0]
        save_document(pdf, output)
    return {"pageCount": total, "order": order}
