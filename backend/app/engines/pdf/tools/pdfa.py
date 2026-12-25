"""PDF to PDF/A. A result is returned only if veraPDF accepts it."""

import tempfile
from pathlib import Path
from typing import Any

import pikepdf
from pikepdf import Array, Dictionary, Name, Pdf
from pikepdf.models.metadata import decode_pdf_date, encode_pdf_date

from app.engines.pdf import verapdf
from app.engines.pdf.document import (
    InvalidParameters,
    ToolError,
    complete_trailer,
    dictionaries,
    open_document,
)
from app.engines.pdf.icc import srgb_profile
from app.engines.pdf.substitute import embed_missing_fonts
from app.engines.pdf.tools.compress import has_signatures

LEVELS = {"PDF/A-1b": "1b", "PDF/A-2b": "2b", "PDF/A-3b": "3b"}
ALLOWED_ACTIONS = {"/GoTo", "/GoToR", "/Thread", "/URI", "/Named", "/SubmitForm"}


def level_of(parameters: dict[str, Any]) -> str:
    given = str(parameters.get("conformanceLevel") or parameters.get("level") or "PDF/A-2b")
    for name, short in LEVELS.items():
        if given.lower().replace(" ", "") in (name.lower(), short):
            return name
    raise InvalidParameters("'conformanceLevel' must be PDF/A-1b, PDF/A-2b or PDF/A-3b.")


def to_pdfa(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    level = level_of(parameters)
    if verapdf.command() is None:
        raise ToolError(
            "PDF/A is not available, because the validator is not installed on this server.",
            "PDFA_VALIDATOR_UNAVAILABLE",
        )
    warnings: list[str] = []
    with open_document(inputs[0]) as pdf:
        count = len(pdf.pages)
        if has_signatures(pdf):
            warnings.append("The digital signature in the file is no longer valid.")
        _remove_forbidden(pdf, level, warnings)
        embedded, missing = embed_missing_fonts(pdf)
        if embedded:
            warnings.append(f"Added {embedded} missing font(s) with the same letter widths.")
        if missing:
            raise ToolError(
                "The document uses fonts that it does not contain, and there is no free "
                f"replacement for them: {', '.join(missing)[:300]}.",
                "FONT_NOT_EMBEDDED",
            )
        _annotations(pdf, level)
        if level == "PDF/A-3b":
            _describe_files(pdf)
        _colours(pdf)
        _metadata(pdf, level)
        output.parent.mkdir(parents=True, exist_ok=True)
        old = level == "PDF/A-1b"
        complete_trailer(pdf)
        pdf.save(
            output,
            min_version="1.4" if old else "1.7",
            force_version="1.4" if old else "",
            object_stream_mode=pikepdf.ObjectStreamMode.disable if old
            else pikepdf.ObjectStreamMode.generate,
            stream_decode_level=pikepdf.StreamDecodeLevel.generalized,
            recompress_flate=False,
        )
    try:
        valid, failures = verapdf.check(output, LEVELS[level])
    except ToolError:
        output.unlink(missing_ok=True)
        raise
    if not valid:
        output.unlink(missing_ok=True)
        reasons = list(dict.fromkeys(str(rule["description"]) for rule in failures))
        raise ToolError(
            f"This document cannot be converted to {level} without changing how it looks. "
            f"{'Try PDF/A-2b, which allows transparency. ' if old else ''}"
            f"First problem: {reasons[0][:300] if reasons else 'unknown'}",
            "PDFA_NOT_POSSIBLE",
            {"failedRules": reasons[:10]},
        )
    return {
        "pageCount": count, "conformanceLevel": level, "validatedBy": "veraPDF",
        "isCompliant": True, "warnings": warnings,
    }


def _remove_forbidden(pdf: Pdf, level: str, warnings: list[str]) -> None:
    root = pdf.Root
    removed = False
    for key in ("/OpenAction", "/AA"):
        if key in root and (key == "/AA" or _forbidden(root[key])):
            del root[key]
            removed = True
    names = root.get("/Names")
    if isinstance(names, Dictionary) and "/JavaScript" in names:
        del names["/JavaScript"]
        removed = True
    form = root.get("/AcroForm")
    if isinstance(form, Dictionary):
        if "/XFA" in form:
            del form["/XFA"]
        if form.get("/NeedAppearances"):
            pdf.generate_appearance_streams()
            form.NeedAppearances = False
    for item in dictionaries(pdf):
        if "/AA" in item:
            del item["/AA"]
            removed = True
        if _forbidden(item.get("/A")):
            del item["/A"]
            removed = True
    if removed:
        warnings.append("Removed scripts and automatic actions, which PDF/A forbids.")
    if level != "PDF/A-3b" and len(pdf.attachments):
        del root.Names["/EmbeddedFiles"]
        if "/AF" in root:
            del root["/AF"]
        for page in pdf.pages:
            kept = [a for a in page.obj.get("/Annots", []) if a.get("/Subtype") !=
                    Name.FileAttachment]
            if "/Annots" in page.obj:
                page.obj.Annots = Array(kept)
        warnings.append("Removed the attached files. Only PDF/A-3b can keep them.")
    for item in pdf.objects:
        if isinstance(item, pikepdf.Stream):
            if item.get("/Interpolate"):
                item.Interpolate = False
            for key in ("/Alternates", "/OPI", "/PS"):
                if key in item:
                    del item[key]
    if level == "PDF/A-1b":  # A group without real transparency changes nothing
        for page in pdf.pages:
            if "/Group" in page.obj:
                del page.obj["/Group"]


def _forbidden(action: Any) -> bool:
    return isinstance(action, Dictionary) and "/S" in action and (
        str(action.S) not in ALLOWED_ACTIONS
    )


def _annotations(pdf: Pdf, level: str) -> None:
    for page in pdf.pages:
        for annotation in page.obj.get("/Annots", []):
            if not isinstance(annotation, Dictionary) or annotation.get("/Subtype") == Name.Popup:
                continue
            flags = int(annotation.get("/F", 0))
            if flags & (1 | 2 | 32):  # Invisible, hidden, no view: it must stay out of sight
                raise ToolError(
                    "The document has hidden notes or fields, which PDF/A forbids. Remove or "
                    "flatten them first.",
                    "PDFA_NOT_POSSIBLE",
                )
            annotation.F = (flags | 4) & ~256
            looks = annotation.get("/AP")
            for key in ("/D", "/R"):  # How it looks while the mouse is on it
                if isinstance(looks, Dictionary) and key in looks:
                    del looks[key]
            if "/AP" not in annotation and annotation.get("/Subtype") in (
                Name.Text, Name.FileAttachment
            ):
                annotation.AP = Dictionary(N=_note_icon(pdf, annotation))
            if level == "PDF/A-1b" and "/CA" in annotation and float(annotation.CA) == 1:
                del annotation["/CA"]


def _note_icon(pdf: Pdf, annotation: Any) -> pikepdf.Stream:
    """Viewers draw their own icon for notes without a picture, but PDF/A needs one."""
    x0, y0, x1, y1 = (float(v) for v in annotation.Rect)
    width, height = max(1.0, abs(x1 - x0)), max(1.0, abs(y1 - y0))
    size = f"0.5 0.5 {width - 1:.2f} {height - 1:.2f} re B"
    icon = pikepdf.Stream(pdf, f"1 0.95 0.6 rg 0.3 0.3 0.3 RG 1 w {size}".encode())
    icon.Type, icon.Subtype = Name.XObject, Name.Form
    icon.BBox = Array([0, 0, width, height])
    icon.Resources = Dictionary()
    return icon


def _describe_files(pdf: Pdf) -> None:
    """PDF/A-3 wants the type and the purpose of every attached file."""
    files = Array()
    for item in dictionaries(pdf):
        if not isinstance(item.get("/EF"), Dictionary):
            continue
        item.Type = Name.Filespec
        name = item.get("/UF", item.get("/F", pikepdf.String("attachment")))
        item.F = item.UF = name
        if "/AFRelationship" not in item:
            item.AFRelationship = Name.Unspecified
        for stream in item.EF.values():
            if isinstance(stream, pikepdf.Stream):
                stream.Type = Name.EmbeddedFile
                if "/Subtype" not in stream:
                    stream.Subtype = Name("/application/octet-stream")
        files.append(item)
    if len(files):
        pdf.Root.AF = files


def _colours(pdf: Pdf) -> None:
    profile = pikepdf.Stream(pdf, srgb_profile())
    profile.N = 3
    pdf.Root.OutputIntents = Array([pdf.make_indirect(Dictionary(
        Type=Name.OutputIntent, S=Name.GTS_PDFA1,
        OutputConditionIdentifier="sRGB IEC61966-2.1", Info="sRGB IEC61966-2.1",
        RegistryName="http://www.color.org", DestOutputProfile=profile,
    ))])


def _metadata(pdf: Pdf, level: str) -> None:
    if "/Metadata" in pdf.Root:
        del pdf.Root["/Metadata"]
    for item in dictionaries(pdf):  # Descriptions of single images may use unknown formats
        if "/Metadata" in item:
            del item["/Metadata"]
    if "/Info" in pdf.trailer:
        for key in ("/CreationDate", "/ModDate"):
            _repair_date(pdf.docinfo, key)
    with pdf.open_metadata(set_pikepdf_as_editor=False, update_docinfo=True) as xmp:
        if "/Info" in pdf.trailer:
            xmp.load_from_docinfo(pdf.docinfo)
        xmp["pdfaid:part"] = level[6]
        xmp["pdfaid:conformance"] = "B"


def _repair_date(information: Any, key: str) -> None:
    """Some programs write dates with extra characters, which must match the XMP data."""
    if key not in information:
        return
    try:
        moment = decode_pdf_date(str(information[key]).strip().rstrip("'"))
        information[key] = encode_pdf_date(moment)
    except (ValueError, TypeError):
        del information[key]


def validate(content: bytes, level: str) -> tuple[bool, list[dict[str, Any]]]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "document.pdf"
        path.write_bytes(content)
        open_document(path).close()
        return verapdf.check(path, LEVELS[level])
