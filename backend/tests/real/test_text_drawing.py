"""Text that we draw looks like the text that a browser draws, and can be read again."""

import base64
import unicodedata
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from app.engines.pdf.text import FAMILIES, FONTS, draw_text, font_runs
from tests.real.helpers import page_text, pdfium_text, render, run_tool

# Every text has vowel signs that stand before, around or below their consonant
TEXTS = {
    "NotoSans-Regular": "Office AVATAR fi Größe Ελλάδα Привет",
    "NotoSansTamil-Regular": "நூலகத்தின் அறிக்கை புத்தகங்களை கொடுத்து மே கௌ ஸ்ரீ கூட்டு",
    "NotoSansDevanagari-Regular": "हिन्दी में किताबें क्षत्रिय र्कि प्रार्थना",
    "NotoSansTelugu-Regular": "తెలుగు పుస్తకాలు కృష్ణ క్షమించు",
    "NotoSansKannada-Regular": "ಕನ್ನಡ ಪುಸ್ತಕಗಳು ಕೃಷ್ಣ ಕೊಡು",
    "NotoSansMalayalam-Regular": "മലയാളം പുസ്തകങ്ങൾ കൊടുക്കുക കേരളം",
    "NotoSansBengali-Regular": "বাংলা বইগুলি কোথায় ক্ষমতা",
    "NotoSansGujarati-Regular": "ગુજરાતી પુસ્તકો કિતાબ ક્ષમા",
    "NotoSansGurmukhi-Regular": "ਪੰਜਾਬੀ ਕਿਤਾਬਾਂ ਸ੍ਰੀ",
}


def drawn(folder: Path, text: str) -> Path:
    canvas = Canvas(str(folder / "ours.pdf"), pagesize=(595, 100))
    draw_text(canvas, 30, 50, text, 12)
    canvas.save()
    return folder / "ours.pdf"


def ink(path: Path) -> Image.Image:
    """The dark part of the page, as a picture of a fixed size."""
    dark = render(path, 1, 4).min(axis=2) < 128
    rows, columns = np.flatnonzero(dark.any(axis=1)), np.flatnonzero(dark.any(axis=0))
    cut = dark[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]
    return Image.fromarray((cut * 255).astype("uint8"))


def test_every_font_is_tested() -> None:
    assert set(TEXTS) == set(FAMILIES)


@pytest.mark.parametrize("name", FAMILIES)
def test_text_looks_like_in_a_browser(name: str, tmp_path: Path) -> None:
    text = TEXTS[name]
    assert {font for font, _ in font_runs(text)} == {name}
    font = base64.b64encode((FONTS / f"{name}.ttf").read_bytes()).decode()
    (tmp_path / "a.html").write_text(
        f"<style>@font-face {{ font-family: f; src: url(data:font/ttf;base64,{font}) }}"
        f"p {{ font: 12pt f; white-space: nowrap }}</style><p>{text}</p>"
    )
    run_tool("html-to-pdf", tmp_path / "a.html", tmp_path / "browser.pdf")
    ours, browser = ink(drawn(tmp_path, text)), ink(tmp_path / "browser.pdf")
    assert ours.width == pytest.approx(browser.width, rel=0.01)
    assert ours.height == pytest.approx(browser.height, rel=0.04)
    a = np.asarray(ours.resize(browser.size)) > 128
    b = np.asarray(browser) > 128
    assert (a & b).sum() / (a | b).sum() > 0.8


@pytest.mark.parametrize("name", FAMILIES)
def test_drawn_text_can_be_read_again(name: str, tmp_path: Path) -> None:
    path = drawn(tmp_path, TEXTS[name])
    expected = unicodedata.normalize("NFC", TEXTS[name])
    assert unicodedata.normalize("NFC", page_text(path, 1)).split() == expected.split()
    # PDFium guesses spaces from the distance of the glyphs, and is sometimes wrong
    found = unicodedata.normalize("NFC", pdfium_text(path, 1))
    assert "".join(found.split()) == "".join(expected.split())
