"""Merge, split, extract, remove, organize, rotate, crop, page numbers and watermark."""

import io
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pikepdf
import pytest

from app.core.config import settings
from app.engines.pdf.document import ToolError
from app.engines.pdf.registry import TOOLS
from tests.fixtures.real import ENCRYPTED, THREE_PAGE_TEXT, marker, real, secret
from tests.real.helpers import (
    assert_valid_output,
    dark,
    difference,
    leaks,
    page_text,
    pdfium_text,
    render,
    run,
)

FILES = [f for f in THREE_PAGE_TEXT if f != "truncated.pdf"]
# These tools take other kinds of files. Their limits are tested with their own files
NOT_PDF = {
    "jpg-to-pdf", "scan-to-pdf", "word-to-pdf", "powerpoint-to-pdf", "excel-to-pdf", "html-to-pdf",
}
AI = {"userConsent": True, "targetLanguage": "Tamil"}


@pytest.fixture(autouse=True)
def ai_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    """The AI tools have a provider here, but no test may reach it."""
    for name, value in {
        "AI_PROVIDER": "openai", "AI_API_KEY": "key", "AI_MODEL": "model",
        "AI_BASE_URL": "http://127.0.0.1:9/v1",
    }.items():
        monkeypatch.setattr(settings, name, value)


def looks_like(a: Path, page_a: int, b: Path, page_b: int, limit: float = 0.001) -> None:
    assert difference(render(a, page_a), render(b, page_b)) <= limit


@pytest.mark.parametrize("name", FILES)
def test_merge_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    result = run("merge-pdf", [real(name), real("form.pdf"), real("inherited.pdf")], out)
    assert result["pageCount"] == 7
    assert_valid_output(out, 7, {1: marker(1), 3: marker(3), 4: marker(1), 7: marker(3)})
    for page in (1, 2, 3):
        looks_like(out, page, real(name), page)
        looks_like(out, page + 4, real("inherited.pdf"), page)
    looks_like(out, 4, real("form.pdf"), 1)
    with pikepdf.open(out) as pdf:
        assert {f.fully_qualified_name for f in pdf.acroform.fields} >= {
            "full_name", "agree", "country"
        }


def test_merge_keeps_bookmarks_and_links_real_files(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("merge-pdf", [real("report.pdf"), real("links.pdf"), real("links.pdf")], out)
    assert_valid_output(out, 9)
    with pikepdf.open(out) as pdf:
        ids = [p.obj.objgen for p in pdf.pages]
        with pdf.open_outline() as outline:
            titles = [item.title for item in outline.root]
            targets = [ids.index(item.destination[0].objgen) for item in outline.root]
            assert all(item.children for item in outline.root)
        assert titles == [f"Chapter {i} {marker(i)}" for i in (1, 2, 3)] * 2
        assert targets == [3, 4, 5, 6, 7, 8]
        links = [
            (a.Dest if "/Dest" in a else a.A.D)[0].objgen for a in pdf.pages[6].obj.Annots
        ]
        assert [ids.index(i) for i in links] == [7, 8]


def test_merge_two_forms_with_equal_names_real_files(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("merge-pdf", [real("form.pdf"), real("form.pdf")], out)
    with pikepdf.open(out) as pdf:
        names = [f.fully_qualified_name for f in pdf.acroform.fields]
        assert len(names) == len(set(names)) == 6


SELECT = [("remove-pages", {"pages": "2"}), ("extract-pages", {"pages": [1, 3]}),
          ("split-pdf", {"ranges": "1,3"})]


@pytest.mark.parametrize("tool,parameters", SELECT, ids=[s[0] for s in SELECT])
@pytest.mark.parametrize("name", [*FILES, "attachment.pdf"])
def test_deleted_pages_leave_no_trace_real_files(
    tool: str, parameters: dict[str, Any], name: str, tmp_path: Path
) -> None:
    out = tmp_path / "out.pdf"
    result = run(tool, real(name), out, **parameters)
    if tool == "split-pdf":
        assert result["outputFormat"] == "zip"
        with zipfile.ZipFile(out) as archive:
            assert archive.testzip() is None
            assert len(archive.namelist()) == 2
            archive.extractall(tmp_path / "parts")
        parts = sorted((tmp_path / "parts").iterdir())
        pages = {parts[0]: [1], parts[1]: [3]}
    else:
        pages = {out: [1, 3]}
    for path, kept in pages.items():
        assert_valid_output(path, len(kept), {i: marker(p) for i, p in enumerate(kept, start=1)})
        for new, old in enumerate(kept, start=1):
            looks_like(path, new, real(name), old)
        for gone in {1, 2, 3} - set(kept):
            assert leaks(path, marker(gone)) == []
            # attachment.pdf also names secret 2 in its document-level data, which stays
            if name != "attachment.pdf":
                assert leaks(path, secret(gone)) == []


def test_remaining_bookmarks_still_work_real_files(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("remove-pages", real("links.pdf"), out, pages="2")
    with pikepdf.open(out) as pdf:
        ids = [p.obj.objgen for p in pdf.pages]
        with pdf.open_outline() as outline:
            assert [i.title for i in outline.root] == [
                f"Chapter 1 {marker(1)}", f"Chapter 3 {marker(3)}"
            ]
            assert [ids.index(i.destination[0].objgen) for i in outline.root] == [0, 1]
            assert [len(i.children) for i in outline.root] == [1, 1]
        assert len(pdf.pages[0].obj.Annots) == 1
        assert len(pdf.Root.StructTreeRoot.K) == 2


def test_removing_the_form_page_removes_its_values_real_files(tmp_path: Path) -> None:
    joined, out = tmp_path / "joined.pdf", tmp_path / "out.pdf"
    run("merge-pdf", [real("report.pdf"), real("form.pdf")], joined)
    run("remove-pages", joined, out, pages="4")
    assert_valid_output(out, 3, {1: marker(1)})
    assert leaks(out, "full_name") == []
    assert leaks(out, "Norway") == []


@pytest.mark.parametrize("name", FILES)
def test_organize_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("organize-pages", real(name), out, order="3, 1, 2")
    assert_valid_output(out, 3, {1: marker(3), 2: marker(1), 3: marker(2)})
    for new, old in enumerate([3, 1, 2], start=1):
        looks_like(out, new, real(name), old)


@pytest.mark.parametrize("angle", [90, 180, 270, -90])
@pytest.mark.parametrize("name", FILES)
def test_rotate_real_files(name: str, angle: int, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("rotate-pdf", real(name), out, angle=angle, pages=[2])
    assert_valid_output(out, 3, {n: marker(n) for n in (1, 2, 3)})
    turned = np.rot90(render(real(name), 2), k=(-angle // 90) % 4)
    assert difference(turned, render(out, 2)) < 0.03
    looks_like(out, 1, real(name), 1)
    looks_like(out, 3, real(name), 3)


@pytest.mark.parametrize("name", FILES)
def test_crop_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("crop-pdf", real(name), out, pages="1-2",
        margins={"left": 50, "top": 40, "right": 30, "bottom": 20})
    assert_valid_output(out, 3, {1: marker(1), 2: marker(2)})
    for page in (1, 2):
        before = render(real(name), page, 2)
        after = render(out, page, 2)
        expected = before[80:before.shape[0] - 40, 100:before.shape[1] - 60]
        height = min(expected.shape[0], after.shape[0])
        width = min(expected.shape[1], after.shape[1])
        assert abs(expected.shape[0] - after.shape[0]) <= 2
        assert abs(expected.shape[1] - after.shape[1]) <= 2
        assert difference(expected[:height, :width], after[:height, :width]) < 0.03
    looks_like(out, 3, real(name), 3)


AREAS = {"bottom-center": (0.3, 0.7), "top-left": (0, 0.4), "bottom-right": (0.6, 1)}


@pytest.mark.parametrize("position", AREAS)
@pytest.mark.parametrize("name", [*FILES, "scan.pdf", "tamil.pdf"])
def test_page_numbers_real_files(name: str, position: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    total = 2 if name in ("scan.pdf", "tamil.pdf") else 3
    run("page-numbers", real(name), out, position=position, fontSize=14)
    assert_valid_output(out, total)
    for page in range(1, total + 1):
        before, after = render(real(name), page, 2), render(out, page, 2)
        # The strip is 40 points high (two pixels per point) on every page size
        strip = 80 / before.shape[0]
        left, right = AREAS[position]
        area = (left, 0, right, strip) if "top" in position else (left, 1 - strip, right, 1)
        assert dark(after, area) > dark(before, area) + 0.001
        height, width = before.shape[:2]
        changed = np.abs(before.astype(int) - after.astype(int)).max(axis=2) > 48
        changed[int(area[1] * height): int(area[3] * height),
                int(area[0] * width): int(area[2] * width)] = False
        assert not changed.any(), "Something outside the page number changed"
        assert f"Page {page} of {total}" in pdfium_text(out, page)


@pytest.mark.parametrize("text", ["DRAFT COPY", "இரகசிய ஆவணம்"])
@pytest.mark.parametrize("name", [*FILES, "scan.pdf", "tamil.pdf"])
def test_watermark_real_files(name: str, text: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    total = 2 if name in ("scan.pdf", "tamil.pdf") else 3
    run("watermark", real(name), out, text=text, opacity=0.5, pages="1")
    assert_valid_output(out, total, {1: marker(1)} if name != "scan.pdf" else None)
    before, after = render(real(name), 1), render(out, 1)
    height, width = before.shape[:2]
    middle = (slice(height // 4, 3 * height // 4), slice(width // 4, 3 * width // 4))
    assert difference(before[middle], after[middle]) > 0.02
    # The original stays visible: nothing becomes lighter
    assert (after.astype(int) - before.astype(int)).max() < 90
    looks_like(out, 2, real(name), 2)


@pytest.mark.parametrize("tool", sorted(set(TOOLS) - NOT_PDF - {"unlock-pdf"}))
@pytest.mark.parametrize("name", ENCRYPTED)
def test_encrypted_files_are_refused_real_files(tool: str, name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    with pytest.raises(ToolError) as error:
        run(tool, [real(name), real(name)], out, pages="1", order="1,2,3", text="x",
            password="x", operations=[{"type": "text", "text": "x"}], fieldValues={"a": "b"}, **AI)
    assert error.value.code == "PASSWORD_REQUIRED"
    assert not out.exists()


@pytest.mark.parametrize("tool", sorted(set(TOOLS) - NOT_PDF))
def test_page_limit_applies_to_every_tool(
    tool: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "MAX_PAGES_PER_JOB", 2)
    with pytest.raises(ToolError) as error:
        source = real("encrypted_aes256.pdf") if tool == "unlock-pdf" else real("report.pdf")
        run(tool, [source, source], tmp_path / "out.pdf", pages="1", order="1,2,3", text="x",
            password="open-sesame-42", operations=[{"type": "text", "text": "x"}],
            fieldValues={"a": "b"}, **AI)
    assert error.value.code == "TOO_MANY_PAGES"


def test_bad_page_choices_are_refused(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    for tool, parameters in [
        ("rotate-pdf", {"angle": 45}), ("rotate-pdf", {"pages": "9"}),
        ("remove-pages", {"pages": "1-3"}), ("remove-pages", {}), ("extract-pages", {}),
        ("organize-pages", {"order": "1,1,2"}), ("crop-pdf", {"margins": {"left": 900}}),
        ("page-numbers", {"position": "middle"}), ("watermark", {"text": "x" * 300}),
        ("split-pdf", {"ranges": "2-9"}), ("extract-pages", {"pages": "-1"}),
    ]:
        with pytest.raises(ToolError) as error:
            run(tool, real("report.pdf"), out, **parameters)
        assert error.value.code == "INVALID_PARAMETERS", (tool, parameters)
    with pytest.raises(ToolError) as error:
        run("watermark", real("report.pdf"), out, text="漢字")
    assert error.value.code == "UNSUPPORTED_CHARACTERS"


def test_shared_resources_do_not_keep_images_of_deleted_pages(tmp_path: Path) -> None:
    source, out = tmp_path / "in.pdf", tmp_path / "out.pdf"
    with pikepdf.open(real("report.pdf")) as pdf:
        shared = pdf.make_indirect(pikepdf.Dictionary(dict(pdf.pages[0].obj.Resources.items())))
        for page in pdf.pages:
            page.obj.Resources = shared
        pdf.save(source)
    run("remove-pages", source, out, pages="1")
    with pikepdf.open(out) as pdf:
        assert not [o for o in pdf.objects
                    if isinstance(o, pikepdf.Stream) and o.get("/Subtype") == "/Image"]
    assert_valid_output(out, 2, {1: marker(2)})


def test_page_text_helper_reads_the_fixture() -> None:
    assert marker(1) in page_text(real("report.pdf"), 1)
    assert io.BytesIO(real("report.pdf").read_bytes()).read(5) == b"%PDF-"


@pytest.mark.parametrize("tool", sorted(set(TOOLS) - NOT_PDF - {"repair-pdf"}))
@pytest.mark.parametrize("missing", ["part of page 3", "all of page 3"])
def test_lost_pages_are_never_returned_as_blank_pages(
    tool: str, missing: str, tmp_path: Path
) -> None:
    data = real("truncated.pdf").read_bytes()
    if missing == "all of page 3":
        data = data[: data.index(b"12 0 obj")]
    source = tmp_path / "in.pdf"
    source.write_bytes(data)
    out = tmp_path / "out.pdf"
    with pytest.raises(ToolError) as error:
        TOOLS[tool]([source, source], out, {
            "order": [3, 2, 1], "pages": "1", "ranges": "1; 2-3", "angle": 90, "text": "DRAFT",
            "password": "secret-42", "signerName": "Asha", "terms": ["SECRET"],
            "margins": {"top": 10}, "fieldValues": {"a": "b"}, **AI,
            "operations": [
                {"type": "text", "pageNumber": 1, "text": "Added", "x": 60, "y": 60}
            ],
        })
    assert error.value.code == "INVALID_PDF"
    assert not out.exists()
