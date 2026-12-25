"""Phase 7 review: a request that has no effect, or is not understood, must not succeed."""

from pathlib import Path
from typing import Any

import pytest

from app.engines.pdf.document import ToolError
from app.engines.pdf.registry import SETTINGS, TOOLS
from tests.fixtures.real import real
from tests.real.helpers import run_tool

PLACE = {"pageNumber": 1, "x": 50, "y": 50, "width": 100, "height": 40}
INVISIBLE = "\u200b\u2060"


@pytest.mark.parametrize(("tool", "settings"), [
    ("rotate-pdf", {"angle": 0}),
    ("rotate-pdf", {"angle": 360}),
    ("rotate-pdf", {"angle": 45}),
    ("rotate-pdf", {"rotation": 180}),  # The name of the setting is wrong
    ("watermark", {}),
    ("watermark", {"text": ""}),
    ("watermark", {"text": INVISIBLE}),
    ("watermark", {"text": "Draft", "colour": "red"}),
    ("page-numbers", {"margin": 50}),
    ("crop-pdf", {"top": 0, "right": 0, "bottom": 0, "left": 0}),
    ("crop-pdf", {"cropBox": [0, 0, 5000, 5000]}),
    ("ocr-pdf", {"languages": ["tam"]}),
    ("pdf-to-pdfa", {"conformance": "3b"}),
    ("redact-pdf", {"searchTerms": ["PAGE1-MARKER"]}),
    ("sign-pdf", {"signerName": INVISIBLE}),
    ("edit-pdf", {"operations": [{"type": "add_text", "text": INVISIBLE, **PLACE}]}),
    ("edit-pdf", {"operations": [{"type": "add_text", "text": "a", "opacity": 0, **PLACE}]}),
])
def test_request_without_effect_fails(tool: str, settings: dict[str, Any], tmp_path: Path) -> None:
    with pytest.raises(ToolError) as caught:
        run_tool(tool, real("report.pdf"), tmp_path / "out.pdf", **settings)
    assert caught.value.code == "INVALID_PARAMETERS"
    assert not (tmp_path / "out.pdf").exists()


def test_every_tool_names_its_settings() -> None:
    assert SETTINGS.keys() == TOOLS.keys()


def test_redact_says_which_text_was_not_found(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    result = run_tool("redact-pdf", real("report.pdf"), out,
                      terms=["PAGE1-MARKER", "Asha Kumar 77"], targetText="PAGE2-MARKER")
    assert result["textMatches"] >= 2
    assert result["termsNotFound"] == [3]
    assert result["warnings"][0].startswith("NOT FOUND")
    assert "Asha" not in str(result)


def test_redact_warns_about_pictures(tmp_path: Path) -> None:
    result = run_tool("redact-pdf", real("report.pdf"), tmp_path / "out.pdf",
                      terms=["PAGE3-MARKER"])
    pictures = [w for w in result["warnings"] if "pictures" in w]
    assert len(pictures) == 1
    assert result["termsNotFound"] == []
