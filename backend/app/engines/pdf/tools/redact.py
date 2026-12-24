"""Redact PDF. Pages with redactions become images, so nothing can hide behind the boxes."""

import io
import tempfile
from pathlib import Path
from typing import Any

import pikepdf
from pdfminer.converter import TextConverter
from pdfminer.layout import LAParams
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pikepdf import Array, Dictionary, Name, Page, Pdf
from PIL import Image, ImageChops, ImageDraw

from app.engines.pdf.document import (
    InvalidParameters,
    ToolError,
    dictionaries,
    number,
    open_document,
    save_document,
)
from app.engines.pdf.find import (
    Box,
    Terms,
    find_on_page,
    hidden_matches,
    normalize,
    strings,
    without_notes,
)
from app.engines.pdf.images import Renderer, image_stream, jpeg_bytes
from app.engines.pdf.pages import visual_matrix, visual_rect, visual_size
from app.engines.pdf.purge import purge_pages

DPI = 200
MEDIA = (Name.FileAttachment, Name.RichMedia, Name.Screen, Name.Movie, Name.Sound, Name("/3D"))


def redact(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    raw_terms = _terms(parameters)
    terms = Terms(raw_terms)
    if raw_terms and not terms:
        raise InvalidParameters("The text to redact has no visible characters.")
    dpi = number(parameters, "dpi", DPI, 200, 400)
    output.parent.mkdir(parents=True, exist_ok=True)

    with open_document(inputs[0]) as pdf, tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        regions = _regions(parameters.get("regions"), pdf)
        if not terms and not regions:
            raise InvalidParameters("Enter the text to redact, or mark the areas to redact.")

        # Form values and comments become part of the page here, so they are searched and
        # rendered like all other content.
        flat = Path(tmp) / "flat.pdf"
        with open_document(inputs[0]) as copy:
            form = copy.Root.get("/AcroForm")
            if isinstance(form, Dictionary) and form.get("/NeedAppearances"):
                copy.generate_appearance_streams()
            copy.flatten_annotations("screen")
            save_document(copy, flat)

        boxes: dict[int, list[Box]] = {}
        for index, box in regions:
            boxes.setdefault(index, []).append(box)
        matches = 0
        no_text: list[int] = []
        missing = {i: Terms([term]) for i, term in enumerate(raw_terms, 1)}
        with Renderer(flat) as renderer:
            if terms:
                for index in range(len(pdf.pages)):
                    page = renderer.pdf[index]
                    found, text = find_on_page(page, terms, raw_terms)
                    page.close()
                    matches += len(found)
                    missing = {i: t for i, t in missing.items() if not t.match(text)}
                    if found:
                        boxes.setdefault(index, []).extend(b for match in found for b in match)
                    elif not normalize(text) and index not in boxes:
                        no_text.append(index + 1)
            missing = _still_missing(pdf, missing)
            pictures = [i + 1 for i in range(len(pdf.pages)) if terms and i not in boxes
                        and i + 1 not in no_text and _shows_picture(pdf.pages[i].obj)]
            hidden = _clean_document(pdf, terms, bool(parameters.get("sanitizeMetadata", True)))
            if terms and not matches and not hidden["matches"]:
                _nothing_found(no_text)
            for index in sorted(boxes):
                _replace_page(pdf, renderer, index, boxes[index], dpi)
        for page in pdf.pages:
            if "/Thumb" in page.obj:
                del page.obj["/Thumb"]
        save_document(pdf, output)
        count = len(pdf.pages)

    try:
        _verify(output, terms, count)
    except Exception:
        output.unlink(missing_ok=True)
        raise

    changed = [i + 1 for i in sorted(boxes)]
    warnings = []
    if changed:
        warnings.append(
            f"These pages are now images and their text cannot be selected: "
            f"{', '.join(map(str, changed))}. Bookmarks and links to them were removed."
        )
    if missing:
        # By position, because warnings are stored and the text is private
        warnings.insert(0, "NOT FOUND, so not removed: entry "
                        f"{', '.join(map(str, missing))} of your list of texts.")
    if hidden["attachments"]:
        warnings.append("Attached files were removed, because they cannot be checked.")
    if hidden["signatures"]:
        warnings.append("Digital signatures were removed. Redaction makes them invalid.")
    if no_text:
        warnings.append(
            "These pages have no text layer, so the text search cannot see their images: "
            f"{', '.join(map(str, no_text))}. Mark areas on them, or run OCR first."
        )
    if pictures:
        warnings.append(
            "These pages have pictures, and the text search cannot see text inside them: "
            f"{', '.join(map(str, pictures))}. Look at them, and mark areas if necessary."
        )
    return {
        "pageCount": count,
        "termsNotFound": list(missing),
        "redactionsApplied": matches + len(regions) + hidden["matches"],
        "textMatches": matches,
        "regionCount": len(regions),
        "hiddenMatches": hidden["matches"],
        "redactedPages": changed,
        "pagesWithoutText": no_text,
        "attachmentsRemoved": hidden["attachments"],
        "metadataSanitized": hidden["sanitized"],
        "warnings": warnings,
    }


def _terms(parameters: dict[str, Any]) -> list[str]:
    values: list[Any] = []
    for name in ("targetText", "text", "terms"):
        value = parameters.get(name)
        values += value if isinstance(value, list) else [value] if value else []
    if not all(isinstance(v, str) for v in values) or len(values) > 200:
        raise InvalidParameters("The text to redact must be text, with at most 200 entries.")
    terms = [v.strip() for v in values if v.strip()]
    if any(len(t) > 500 for t in terms):
        raise InvalidParameters("Each text to redact can have at most 500 characters.")
    return terms


def _still_missing(pdf: Pdf, missing: dict[int, Terms]) -> dict[int, Terms]:
    """Remove the terms that are in hidden parts of the file, such as its title."""
    if not missing:
        return {}
    texts = []
    for obj in pdf.objects:
        texts += [text for _, _, text in strings(obj)]
        if isinstance(obj, Dictionary):
            texts += _state_names(obj)
        elif isinstance(obj, pikepdf.Stream) and obj.get("/Type") == Name.Metadata:
            texts.append(obj.read_bytes().decode("utf-8", "replace"))
    return {i: t for i, t in missing.items() if not any(t.match(text) for text in texts)}


def _shows_picture(owner: Any, depth: int = 0) -> bool:
    """True if a page, or a form on it, has a picture that is large enough for text."""
    resources = owner.get("/Resources")
    pictures = resources.get("/XObject") if isinstance(resources, Dictionary) else None
    if not isinstance(pictures, Dictionary) or depth > 5:
        return False
    for item in pictures.values():
        if not isinstance(item, pikepdf.Stream):
            continue
        if item.get("/Subtype") == Name.Image:
            if min(int(item.get("/Width", 0)), int(item.get("/Height", 0))) >= 16:
                return True
        elif _shows_picture(item, depth + 1):
            return True
    return False


def _regions(value: Any, pdf: Pdf) -> list[tuple[int, Box]]:
    """Areas in points from the top left corner of the displayed page."""
    if not value:
        return []
    if not isinstance(value, list) or len(value) > 5000:
        raise InvalidParameters("'regions' must be a list of areas.")
    result = []
    for item in value:
        try:
            page = int(item.get("page") or item.get("pageNumber"))
            x, y, width, height = (float(item[k]) for k in ("x", "y", "width", "height"))
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            raise InvalidParameters(
                "Each area needs a page, x, y, width and height."
            ) from err
        if not 1 <= page <= len(pdf.pages):
            raise InvalidParameters(f"Page {page} is out of bounds (1 to {len(pdf.pages)}).")
        shown_width, shown_height = visual_size(pdf.pages[page - 1])
        left, top = max(0.0, x), max(0.0, y)
        right, bottom = min(shown_width, x + width), min(shown_height, y + height)
        if not (right > left and bottom > top):
            raise InvalidParameters(f"An area on page {page} is empty or outside the page.")
        box = visual_rect(pdf.pages[page - 1], left, top, right - left, bottom - top)
        result.append((page - 1, box))
    return result


def _nothing_found(no_text: list[int]) -> None:
    message = "The text was not found, so nothing was redacted."
    if no_text:
        message += (
            " Some pages are scans without a text layer. Text search cannot see their images."
            " Mark the areas to redact, or run OCR first."
        )
    raise ToolError(message, "NO_MATCHES_FOUND", {"pagesWithoutText": no_text})


def _replace_page(
    pdf: Pdf, renderer: Renderer, index: int, boxes: list[Box], dpi: float
) -> None:
    page = pdf.pages[index]
    image = renderer.image(index, dpi)
    width, height = visual_size(page)
    across, down = image.width / width, image.height / height
    a, b, c, d, e, f = visual_matrix(page)
    draw = ImageDraw.Draw(image)
    for x0, y0, x1, y1 in boxes:
        corners = []
        for px, py in ((x0, y0), (x1, y1)):
            # The inverse of a rotation matrix is its transpose
            vx, vy = a * (px - e) + b * (py - f), c * (px - e) + d * (py - f)
            corners.append((vx * across, (height - vy) * down))
        (ax, ay), (bx, by) = corners
        left, right, top, bottom = min(ax, bx), max(ax, bx), min(ay, by), max(ay, by)
        pad = 2 + 0.08 * min(right - left, bottom - top)
        draw.rectangle((left - pad, top - pad, right + pad, bottom + pad), fill="black")

    if _is_grey(image):
        image = image.convert("L")
    plain = image_stream(pdf, image)
    small = jpeg_bytes(image, 92)
    if len(plain.read_raw_bytes()) > len(small):
        plain = image_stream(pdf, image, small)
    new = Dictionary(
        Type=Name.Page,
        MediaBox=Array([0, 0, round(width, 4), round(height, 4)]),
        Resources=Dictionary(XObject=Dictionary(Im0=pdf.make_indirect(plain))),
        Contents=pdf.make_stream(f"q {width:.4f} 0 0 {height:.4f} 0 0 cm /Im0 Do Q".encode()),
    )
    if "/UserUnit" in page.obj:
        new.UserUnit = page.obj.UserUnit
    pdf.pages.insert(index + 1, Page(pdf.make_indirect(new)))
    purge_pages(pdf, [index])


def _is_grey(image: Image.Image) -> bool:
    red, green, blue = image.split()
    return not any(
        ImageChops.difference(first, second).getbbox()
        for first, second in ((red, green), (green, blue))
    )


def _clean_document(pdf: Pdf, terms: Terms, sanitize: bool) -> dict[str, Any]:
    """Remove matches from everything that is not page content."""
    matches = 0
    root = pdf.Root
    attachments = len(pdf.attachments)
    names = root.get("/Names")
    if isinstance(names, Dictionary):
        for name in ("/EmbeddedFiles", "/JavaScript"):
            if name in names:
                del names[name]
    for name in ("/Collection", "/AF", "/PieceInfo", "/Perms", "/DSS", "/SpiderInfo"):
        if name in root:
            del root[name]

    signatures = 0
    for obj in dictionaries(pdf):
        for name in ("/AF", "/PieceInfo"):
            if name in obj:
                del obj[name]
        if obj.get("/FT") == Name.Sig and "/V" in obj:
            del obj["/V"]
            signatures += 1
    form = root.get("/AcroForm")
    if isinstance(form, Dictionary):
        for name in ("/XFA", "/SigFlags"):
            if name in form:
                del form[name]

    for page in pdf.pages:
        annots = page.obj.get("/Annots")
        if not isinstance(annots, Array):
            continue
        kept = []
        for annot in annots:
            if not isinstance(annot, Dictionary):
                continue
            if annot.get("/Subtype") in MEDIA:
                attachments += 1
                continue
            if terms and any(terms.match(n) for n in _state_names(annot)):
                matches += 1
                _forget_field(pdf, annot)
                continue
            kept.append(annot)
        if len(kept) != len(annots):
            page.obj.Annots = Array(kept)

    for obj in pdf.objects:
        if (
            isinstance(obj, pikepdf.Stream) and obj.get("/Subtype") == Name.Image
            and obj.get("/Filter") in (Name.DCTDecode, Array([Name.DCTDecode]))
        ):
            data = obj.read_raw_bytes()
            if data[:2] == b"\xff\xd8" and (clean := without_notes(data)) != data:
                parms: Any = obj.get("/DecodeParms")
                obj.write(clean, filter=Name.DCTDecode, decode_parms=parms)

    info = pdf.trailer.get("/Info")
    if terms:
        for source in (info, root.get("/Metadata")):
            if isinstance(source, pikepdf.Stream):
                text = source.read_bytes().decode("utf-8", "replace")
                matches += terms.match(text)
            elif isinstance(source, Dictionary):
                matches += sum(terms.match(t) for _, _, t in strings(source))
    if sanitize or (terms and _holds_term(root.get("/Metadata"), terms)):
        if "/Metadata" in root:
            del root["/Metadata"]
    if info is not None and (sanitize or (terms and any(
        terms.match(str(k)[1:]) for k in info.keys()
    ))):
        del pdf.trailer["/Info"]
    if terms:
        old = root.get("/Dests")
        if isinstance(old, Dictionary):
            for name in [k for k in old.keys() if terms.match(str(k)[1:])]:
                del old[name]
                matches += 1
        metadata_objects = {info.objgen} if info is not None else set()
        for obj in pdf.objects:
            for container, key, text in list(strings(obj)):
                if terms.match(text):
                    container[key] = pikepdf.String(terms.remove(text))
                    matches += getattr(obj, "objgen", None) not in metadata_objects
            if isinstance(obj, pikepdf.Stream) and obj.get("/Type") == Name.Metadata:
                if _holds_term(obj, terms):
                    obj.write(b"")
    return {
        "matches": matches, "attachments": attachments, "signatures": signatures,
        "sanitized": sanitize,
    }


def _holds_term(stream: Any, terms: Terms) -> bool:
    return isinstance(stream, pikepdf.Stream) and terms.match(
        stream.read_bytes().decode("utf-8", "replace")
    )


def _state_names(annot: Any) -> list[str]:
    """Checkbox and radio button values are stored as names, not as text."""
    found = [str(annot[k])[1:] for k in ("/AS", "/V", "/DV") if isinstance(annot.get(k), Name)]
    appearance = annot.get("/AP")
    if isinstance(appearance, Dictionary):
        for value in appearance.values():
            if isinstance(value, Dictionary) and not isinstance(value, pikepdf.Stream):
                found += [str(k)[1:] for k in value.keys()]
    parent = annot.get("/Parent")
    if isinstance(parent, Dictionary) and isinstance(parent.get("/V"), Name):
        found.append(str(parent.V)[1:])
    return found


def _forget_field(pdf: Pdf, widget: Any) -> None:
    """Empty a form field, so that no reference keeps its value."""
    parent = widget.get("/Parent")
    for obj in (widget, parent):
        if isinstance(obj, Dictionary):
            for name in ("/V", "/DV", "/AS", "/AP", "/Opt", "/MK"):
                if name in obj:
                    del obj[name]
    form = pdf.Root.get("/AcroForm")
    if isinstance(form, Dictionary) and isinstance(form.get("/Fields"), Array):
        gone = {widget.objgen}
        if isinstance(parent, Dictionary):
            gone.add(parent.objgen)
        form.Fields = Array([f for f in form.Fields if f.objgen not in gone])


def _verify(output: Path, terms: Terms, count: int) -> None:
    with open_document(output) as pdf:
        if len(pdf.pages) != count:
            raise ToolError("The redacted file is not complete.")
        left = hidden_matches(pdf, terms) if terms else 0
    if terms:
        with Renderer(output) as renderer:
            left += sum(terms.match(renderer.text(i)) for i in range(count))
        left += sum(terms.match(text) for text in _second_reader(output))
    if left:
        raise ToolError(
            "The text is still in the file in a form that cannot be located. No file was "
            "created. Mark the areas on the page instead.",
            "REDACTION_VERIFICATION_FAILED",
        )


def _second_reader(path: Path) -> list[str]:
    result = []
    resources = PDFResourceManager()
    with path.open("rb") as file:
        for page in PDFPage.get_pages(file):
            page.rotate = 0
            buffer = io.StringIO()
            device = TextConverter(resources, buffer, laparams=LAParams(all_texts=True))
            PDFPageInterpreter(resources, device).process_page(page)
            result.append(buffer.getvalue())
    return result
