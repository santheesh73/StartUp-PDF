"""AI Summarizer and Translate PDF, as jobs with a file as the result."""

import asyncio
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from app.engines.intelligence.ai_provider import (
    LANGUAGES,
    check_request,
    get_ai_provider,
    page_texts,
    summarize_pages,
    translate_pages,
)
from app.engines.pdf.document import InvalidParameters, number
from app.engines.pdf.text import UNKNOWN, draw_text, font_runs, wrap_text

CHECK_IT = "This text was written by an AI and can contain mistakes. Compare it with the original."


def summarize(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    check_request(parameters)
    words = int(number(parameters, "maxWords", 250, 50, 1000))
    pages = page_texts(inputs[0])
    summary = asyncio.run(summarize_pages(get_ai_provider(), pages, words))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(f"{summary}\n\n---\n{CHECK_IT}\n", encoding="utf-8")
    return {"outputFormat": "txt", "pageCount": len(pages), "warnings": [CHECK_IT]}


def translate(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    check_request(parameters)
    language = str(parameters.get("targetLanguage") or "")
    if language not in LANGUAGES:
        raise InvalidParameters(f"Choose one of these languages: {', '.join(sorted(LANGUAGES))}.")
    pages = page_texts(inputs[0])
    translated = asyncio.run(translate_pages(get_ai_provider(), pages, language))
    count, complete = _write_pdf(translated, output)
    warnings = [CHECK_IT, "The layout, images and fonts of the original are not kept."]
    if not complete:
        warnings.append(f"Some characters cannot be shown and were replaced by {UNKNOWN}.")
    return {"pageCount": count, "targetLanguage": language, "warnings": warnings}


MARGIN, SIZE = 56.0, 11.0


def _write_pdf(pages: list[str], output: Path) -> tuple[int, bool]:
    """Write every text on a new page. Returns the pages, and whether all characters exist."""
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(str(output), pagesize=A4)
    width, height = A4
    step = SIZE * 1.6
    count, complete = 0, True
    for page_number, text in enumerate(pages, 1):
        if not text:
            continue
        y = 0.0
        for line in [f"[{page_number}]", *text.splitlines()]:
            line = "".join(
                char for char in line.replace("\t", " ")
                if char.isprintable() or char in "\u200c\u200d"  # These join Indian letters
            )
            drawn = "".join(part for _, part in font_runs(line, replacement=UNKNOWN))
            complete = complete and drawn == line
            for part in wrap_text(line, SIZE, width - 2 * MARGIN, replacement=UNKNOWN) or [""]:
                if y < MARGIN:
                    if count:
                        canvas.showPage()
                    count, y = count + 1, height - MARGIN
                draw_text(canvas, MARGIN, y, part, SIZE, replacement=UNKNOWN)
                y -= step
    canvas.save()
    return count, complete
