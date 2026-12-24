"""Rotate PDF and Crop PDF."""

from pathlib import Path
from typing import Any

from pikepdf import Array

from app.engines.pdf.document import InvalidParameters, number, open_document, save_document
from app.engines.pdf.pages import parse_pages, visible_box, visual_rect, visual_size


def rotate(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    raw = parameters.get("angle", 90)
    try:
        angle = int(raw)
    except (TypeError, ValueError) as err:
        raise InvalidParameters("The rotation angle must be a number.") from err
    if angle % 90:
        raise InvalidParameters("The rotation angle must be a multiple of 90 degrees.")
    if angle % 360 == 0:
        raise InvalidParameters("Choose an angle that turns the pages.")
    with open_document(inputs[0]) as pdf:
        chosen = parse_pages(parameters.get("pages"), len(pdf.pages))
        if not chosen:
            raise InvalidParameters("Choose at least one page to rotate.")
        for index in chosen:
            pdf.pages[index].rotate(angle, relative=True)
        save_document(pdf, output)
        return {
            "pageCount": len(pdf.pages),
            "rotatedPages": [i + 1 for i in chosen],
            "angle": angle % 360,
        }


def crop(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    """Crop by margins (as the reader sees the page) or to a box in PDF coordinates."""
    box = parameters.get("cropBox")
    raw = parameters.get("margins")
    margins = {**parameters, **(raw if isinstance(raw, dict) else {})}
    with open_document(inputs[0]) as pdf:
        chosen = parse_pages(parameters.get("pages"), len(pdf.pages))
        if not chosen:
            raise InvalidParameters("Choose at least one page to crop.")
        cut = False
        for index in chosen:
            page = pdf.pages[index]
            current = visible_box(page)
            if box:
                try:
                    x0, y0, x1, y1 = (float(v) for v in box)
                except (TypeError, ValueError) as err:
                    raise InvalidParameters("'cropBox' must be four numbers.") from err
                new = (
                    max(x0, current[0]), max(y0, current[1]),
                    min(x1, current[2]), min(y1, current[3]),
                )
            else:
                left, right, top, bottom = (
                    number(margins, side, 36, 0, 14400)
                    for side in ("left", "right", "top", "bottom")
                )
                width, height = visual_size(page)
                if width - left - right < 1 or height - top - bottom < 1:
                    raise InvalidParameters("The margins leave nothing of the page.")
                new = visual_rect(page, left, top, width - left - right, height - top - bottom)
            if new[2] - new[0] < 1 or new[3] - new[1] < 1:
                raise InvalidParameters("The crop area is empty or outside the page.")
            cut |= any(abs(a - b) > 0.01 for a, b in zip(new, current, strict=True))
            page.obj.CropBox = Array([round(v, 4) for v in new])
        if not cut:
            raise InvalidParameters("These settings cut nothing off.")
        save_document(pdf, output)
        return {
            "pageCount": len(pdf.pages),
            "croppedPages": [i + 1 for i in chosen],
            "warnings": ["Cropping hides the outer area. The hidden content stays in the file."],
        }
