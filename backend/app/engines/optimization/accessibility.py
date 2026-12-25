"""Simple accessibility checks and repairs."""

from typing import Any
from uuid import UUID

import pikepdf
from pikepdf import Array, Dictionary, Name, String

from app.engines.forms.acroform import form_fields
from app.engines.pdf.document import InvalidParameters, document_bytes, open_document
from app.engines.pdf.find import decode
from app.schemas.optimization import (
    AccessibilityFinding,
    AccessibilityFindingSeverity,
    AccessibilityInspectionResponse,
)

HEADINGS = {"/H", *(f"/H{n}" for n in range(1, 7))}
Severity = AccessibilityFindingSeverity


class PdfAccessibilityEngine:
    @classmethod
    def inspect(cls, content: bytes) -> AccessibilityInspectionResponse:
        with open_document(content) as pdf:
            root = pdf.Root
            tree = root.get("/StructTreeRoot")
            structure = isinstance(tree, Dictionary)
            marks = root.get("/MarkInfo")
            tagged = structure and isinstance(marks, Dictionary) and bool(marks.get("/Marked"))
            title = _title(pdf)
            language = _text(root.get("/Lang"))
            headings = figures = described = 0
            for element in _elements(tree):
                kind = str(element.get("/S", ""))
                headings += kind in HEADINGS
                if kind == "/Figure":
                    figures += 1
                    described += "/Alt" in element or "/ActualText" in element
            pictures = {
                item.objgen for item in pdf.objects
                if isinstance(item, pikepdf.Stream) and item.get("/Subtype") == Name.Image
                and "/ImageMask" not in item
            }
            masks = {
                item[key].objgen for item in pdf.objects if isinstance(item, pikepdf.Stream)
                for key in ("/SMask", "/Mask") if isinstance(item.get(key), pikepdf.Stream)
            }
            images = len(pictures - masks)
            fields = [f for f in form_fields(pdf) if f.kind != "unknown"]
            labelled = sum("/TU" in f.obj for f in fields)

        described = min(described, images)
        findings: list[AccessibilityFinding] = []

        def add(name: str, category: str, good: bool, bad: Severity, yes: str, no: str,
                advice: str) -> None:
            findings.append(AccessibilityFinding(
                id=f"ACC-{name}-{'001' if good else '002'}", category=category,
                severity=Severity.INFO if good else bad, message=yes if good else no,
                remediation="No action needed." if good else advice,
            ))

        add("TAGS", "Structure", tagged, Severity.ERROR,
            "The document has tags that describe its structure.",
            "The document has no tags, so screen readers must guess the reading order.",
            "Export the document again from its source program as a tagged PDF.")
        add("TITLE", "Metadata", bool(title), Severity.ERROR,
            "The document has a title.", "The document has no title.", "Set a title.")
        add("LANG", "Language", bool(language), Severity.WARNING,
            f"The language is '{language}'.", "The language is not set.", "Set the language.")
        add("HEAD", "Structure", headings > 0, Severity.WARNING,
            f"The document has {headings} heading(s).", "The document has no marked headings.",
            "Use heading styles in the source program and export again.")
        if images:
            add("IMG", "AlternativeText", described >= images, Severity.ERROR,
                "All images have a description.",
                f"{images - described} of {images} image(s) have no description.",
                "Add alternative texts in the source program and export again.")
        if fields:
            add("FORM", "Forms", labelled == len(fields), Severity.ERROR,
                "All form fields have a label.",
                f"{len(fields) - labelled} of {len(fields)} form field(s) have no label.",
                "Set a label for each field.")

        score = 30 * tagged + 20 * bool(title) + 15 * bool(language) + 10 * (headings > 0)
        score += round(15 * (described / images if images else 1))
        score += round(10 * (labelled / len(fields) if fields else 1))
        return AccessibilityInspectionResponse(
            fileId=UUID(int=0),
            isTagged=tagged,
            hasTitle=bool(title),
            title=title or None,
            hasLanguage=bool(language),
            language=language or None,
            headingCount=headings,
            imageCount=images,
            imagesWithAltText=described,
            formFieldCount=len(fields),
            formFieldsWithLabels=labelled,
            hasLogicalStructure=structure,
            overallScore=min(100, score),
            complianceEstimate=(
                "Substantially compliant" if score >= 85
                else "Partially compliant" if score >= 50 else "Non-compliant"
            ),
            findings=findings,
        )

    @classmethod
    def remediate(
        cls,
        content: bytes,
        title: str | None = None,
        language: str | None = None,
        form_field_labels: dict[str, str] | None = None,
        image_alt_texts: dict[str, str] | None = None,
    ) -> tuple[bytes, list[str], dict[str, Any]]:
        if image_alt_texts:
            raise InvalidParameters(
                "Image descriptions cannot be added here. Add them in the source program."
            )
        applied: list[str] = []
        updated: dict[str, Any] = {}
        with open_document(content) as pdf:
            if title and title.strip():
                with pdf.open_metadata(set_pikepdf_as_editor=False) as xmp:
                    xmp["dc:title"] = title.strip()
                pdf.docinfo.Title = String(title.strip())
                if not isinstance(pdf.Root.get("/ViewerPreferences"), Dictionary):
                    pdf.Root.ViewerPreferences = Dictionary()
                pdf.Root.ViewerPreferences.DisplayDocTitle = True
                applied.append("Set the document title")
                updated["title"] = title.strip()
            if language and language.strip():
                code = language.strip()
                parts = code.split("-")
                if not all(p.isascii() and p.isalnum() and len(p) <= 8 for p in parts) or not (
                    parts[0].isalpha() and 2 <= len(parts[0]) <= 3
                ):
                    raise InvalidParameters("The language must look like en or en-US.")
                pdf.Root.Lang = String(code)
                applied.append("Set the document language")
                updated["language"] = code
            if form_field_labels:
                fields = {f.name: f for f in form_fields(pdf)}
                unknown = [name for name in form_field_labels if name not in fields]
                if unknown:
                    raise InvalidParameters(f"Unknown form field name: '{unknown[0][:80]}'.")
                for name, label in form_field_labels.items():
                    fields[name].obj.TU = String(label)
                applied.append(f"Set the label of {len(form_field_labels)} form field(s)")
                updated["remediatedFormFields"] = len(form_field_labels)
            if not applied:
                raise InvalidParameters("Give a title, a language or form field labels.")
            return document_bytes(pdf), applied, updated


def _text(value: Any) -> str:
    return decode(value) if isinstance(value, String) else ""


def _title(pdf: pikepdf.Pdf) -> str:
    information = pdf.trailer.get("/Info")
    title = _text(information.get("/Title")) if isinstance(information, Dictionary) else ""
    if title.strip():
        return title.strip()
    if "/Metadata" in pdf.Root:
        try:
            with pdf.open_metadata(update_docinfo=False) as xmp:
                return str(xmp.get("dc:title") or "").strip()
        except Exception:  # noqa: BLE001 - broken XMP data has no title
            return ""
    return ""


def _elements(tree: Any) -> list[Any]:
    found: list[Any] = []
    waiting = [tree] if isinstance(tree, Dictionary) else []
    seen: set[tuple[int, int]] = set()
    while waiting and len(found) < 200_000:
        node = waiting.pop()
        if node.is_indirect:
            if node.objgen in seen:
                continue
            seen.add(node.objgen)
        if "/S" in node:
            found.append(node)
        kids = node.get("/K")
        for kid in kids if isinstance(kids, Array) else [kids]:
            if isinstance(kid, Dictionary):
                waiting.append(kid)
    return found
