"""Phase 7 review: other parts of a file that can keep something of a deleted page."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pikepdf
import pytest
from pikepdf import Array, Dictionary, Name, Pdf

from tests.fixtures.real import real
from tests.real.helpers import assert_valid_output, difference, render, run

TERM = "ZEBRA-4711"


def reply(pdf: Pdf) -> None:
    comment = pdf.make_indirect(Dictionary(
        Type=Name.Annot, Subtype=Name.Text, Contents=TERM, Rect=[0, 0, 9, 9]
    ))
    pdf.pages[1].obj.Annots = Array([comment])
    pdf.pages[0].obj.Annots = Array([pdf.make_indirect(Dictionary(
        Type=Name.Annot, Subtype=Name.Text, Contents="Yes", IRT=comment, Rect=[0, 0, 9, 9]
    ))])


def layer(pdf: Pdf) -> None:
    group = pdf.make_indirect(Dictionary(Type=Name.OCG, Name=TERM))
    other = pdf.make_indirect(Dictionary(Type=Name.OCG, Name="Stays"))
    pdf.Root.OCProperties = Dictionary(
        OCGs=[group, other], D=Dictionary(Order=[other, [group]], ON=[group, other])
    )
    pdf.pages[1].add_resource(group, Name.Properties, Name.MC0)
    pdf.pages[0].add_resource(other, Name.Properties, Name.MC0)
    pdf.pages[0].contents_add(pdf.make_stream(b"/OC /MC0 BDC EMC"))


def shared(pdf: Pdf) -> None:
    """All pages share one list of resources, but only page 2 uses these."""
    resources = Dictionary()
    for page in pdf.pages:
        for name, value in page.resources.items():
            resources[name] = value
    box = {"BBox": [0, 0, 9, 9]}
    note = f"% {TERM}".encode()
    resources.XObject = Dictionary(
        # The picture of the report is missing here, so qpdf leaves the pages alone
        Form=pdf.make_stream(note, Type=Name.XObject, Subtype=Name.Form, **box)
    )
    resources.Pattern = Dictionary(P9=pdf.make_stream(
        note, PatternType=1, PaintType=1, TilingType=1, XStep=9, YStep=9,
        Resources=Dictionary(), **box,
    ))
    resources.Properties = Dictionary(MC0=pdf.make_indirect(Dictionary(ActualText=TERM)))
    pdf.pages[1].contents_add(pdf.make_stream(b"/Form Do /Span /MC0 BDC EMC /Pattern cs /P9 scn"))
    both = pdf.make_indirect(resources)
    for page in pdf.pages:
        page.obj.Resources = both


@pytest.mark.parametrize("hide", [reply, layer, shared])
@pytest.mark.parametrize(("tool", "settings"), [
    ("remove-pages", {"pages": "2"}), ("extract-pages", {"pages": "1, 3"}),
    ("split-pdf", {"ranges": "1"}),
])
def test_nothing_of_a_deleted_page_stays(
    hide: Callable[[Pdf], None], tool: str, settings: dict[str, Any], tmp_path: Path
) -> None:
    source, out = tmp_path / "in.pdf", tmp_path / "out.pdf"
    with pikepdf.open(real("report.pdf")) as pdf:
        hide(pdf)
        pdf.save(source)
    run(tool, source, out, **settings)
    count = 1 if tool == "split-pdf" else 2
    assert_valid_output(out, count)
    with pikepdf.open(out) as pdf:
        for obj in pdf.objects:
            data = repr(obj).encode()
            if isinstance(obj, pikepdf.Stream) and obj.get("/Subtype") != Name.Image:
                data += obj.read_bytes()
            assert TERM.encode() not in data
        if hide is layer:
            assert [str(g.Name) for g in pdf.Root.OCProperties.OCGs] == ["Stays"]
            assert len(pdf.Root.OCProperties.D.ON) == 1
    assert difference(render(source, 1), render(out, 1)) == 0
