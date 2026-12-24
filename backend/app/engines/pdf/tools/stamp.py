"""Page Numbers and Watermark."""

from pathlib import Path
from typing import Any

from reportlab.pdfgen.canvas import Canvas

from app.engines.pdf.document import InvalidParameters, number, open_document, save_document
from app.engines.pdf.overlay import Overlay
from app.engines.pdf.pages import parse_pages
from app.engines.pdf.text import draw_text, fit_size, is_visible, text_width

POSITIONS = {f"{v}-{h}" for v in ("top", "bottom") for h in ("left", "center", "right")}
MARGIN = 36


def add_page_numbers(
    inputs: list[Path], output: Path, parameters: dict[str, Any]
) -> dict[str, Any]:
    position = str(parameters.get("position") or "bottom-center")
    if position not in POSITIONS:
        raise InvalidParameters(f"'position' must be one of {', '.join(sorted(POSITIONS))}.")
    size = number(parameters, "fontSize", 12, 6, 72)
    start = int(number(parameters, "startNumber", 1, 0, 1_000_000))
    pattern = str(parameters.get("format") or "Page {n} of {total}")
    if "{n}" not in pattern or len(pattern) > 100:
        raise InvalidParameters("'format' must contain {n} and have at most 100 characters.")
    vertical, horizontal = position.split("-")

    with open_document(inputs[0]) as pdf, Overlay(pdf) as overlay:
        total = len(pdf.pages)
        chosen = parse_pages(parameters.get("pages"), total)
        if not chosen:
            raise InvalidParameters("Choose at least one page to number.")

        def stamp(label: str) -> Any:
            def draw(canvas: Canvas, width: float, height: float) -> None:
                fitted = fit_size(label, size, max(1.0, width - 2 * MARGIN))
                length = text_width(label, fitted)
                x = {
                    "left": MARGIN,
                    "center": (width - length) / 2,
                    "right": width - MARGIN - length,
                }[horizontal]
                y = height - 20 - fitted if vertical == "top" else 20
                draw_text(canvas, x, y, label, fitted)
            return draw

        last = start + total - 1
        for index in chosen:
            label = pattern.replace("{n}", str(start + index)).replace("{total}", str(last))
            overlay.draw(index, stamp(label))
        overlay.apply()
        save_document(pdf, output)
    return {
        "pageCount": total,
        "numberedPages": [i + 1 for i in chosen],
        "position": position,
    }


def add_watermark(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    text = " ".join(str(parameters.get("text") or "").split())
    if not is_visible(text) or len(text) > 200:
        raise InvalidParameters("The watermark needs 1 to 200 characters.")
    opacity = number(parameters, "opacity", 0.3, 0.05, 1)
    angle = number(parameters, "rotation", 45, -360, 360)
    size = number(parameters, "fontSize", 48, 8, 144)

    def draw(canvas: Canvas, width: float, height: float) -> None:
        fitted = fit_size(text, size, 0.9 * min(width, height) * (1 if angle % 180 == 0 else 1.2),
                          bold=True)
        canvas.saveState()
        canvas.setFillColorRGB(0.45, 0.45, 0.45, alpha=opacity)
        canvas.translate(width / 2, height / 2)
        canvas.rotate(angle)
        draw_text(
            canvas, -text_width(text, fitted, bold=True) / 2, -fitted * 0.35, text, fitted,
            bold=True,
        )
        canvas.restoreState()

    with open_document(inputs[0]) as pdf, Overlay(pdf) as overlay:
        total = len(pdf.pages)
        chosen = parse_pages(parameters.get("pages"), total)
        if not chosen:
            raise InvalidParameters("Choose at least one page to mark.")
        for index in chosen:
            overlay.draw(index, draw)
        overlay.apply()
        save_document(pdf, output)
    return {
        "pageCount": total,
        "watermarkedPages": [i + 1 for i in chosen],
        "opacity": opacity,
        "rotation": angle,
    }
