"""Organize Pages on real files."""

from pathlib import Path

import pytest

from tests.fixtures.real import marker, real
from tests.real.helpers import (
    assert_valid_output,
    difference,
    render,
    run_tool,
)

ORDINARY = ["report.pdf", "embedded_font.pdf"]


@pytest.mark.parametrize("name", ORDINARY)
def test_organize_pages_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run_tool("organize-pages", real(name), out, order=[3, 1, 2])
    assert_valid_output(out, 3, {1: marker(3), 2: marker(1), 3: marker(2)})
    for new, old in enumerate([3, 1, 2], start=1):
        assert difference(render(out, new), render(real(name), old)) < 0.001
