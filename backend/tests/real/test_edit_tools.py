"""Edit PDF and PDF Forms on real files."""

import base64
import io
from pathlib import Path

import numpy as np
import pikepdf
import pytest
from PIL import Image
from reportlab.lib.colors import black, lightyellow
from reportlab.pdfgen.canvas import Canvas

from app.engines.forms.acroform import PdfFormEngine
from app.engines.pdf.document import ToolError
from tests.fixtures.real import THREE_PAGE_TEXT, marker, real
from tests.real.helpers import (
    assert_valid_output,
    dark,
    difference,
    page_text,
    pdfium_text,
    render,
    run,
)

SUITABLE = [*THREE_PAGE_TEXT, "form.pdf", "scan.pdf", "tamil.pdf", "attachment.pdf"]
PAGES = {"form.pdf": 1, "scan.pdf": 2, "tamil.pdf": 2}


def area(image: np.ndarray, x: float, y: float, w: float, h: float) -> np.ndarray:
    return image[int(y * 2):int((y + h) * 2), int(x * 2):int((x + w) * 2)]


@pytest.mark.parametrize("name", SUITABLE)
def test_edit_text_and_shapes_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    pages = PAGES.get(name, 3)
    result = run("edit-pdf", real(name), out, operations=[
        {"type": "text", "page": 1, "text": "APPROVED ஒப்புதல்", "x": 250, "y": 20,
         "fontSize": 16, "color": "#000000"},
        {"type": "rectangle", "page": pages, "x": 260, "y": 400, "width": 100, "height": 40,
         "fillColor": "#00aa00", "strokeColor": "#00aa00"},
    ])
    assert result["appliedOperations"] == 2
    assert_valid_output(out, pages, {1: marker(1)} if name in THREE_PAGE_TEXT else None)
    before, after = render(real(name), 1, 2), render(out, 1, 2)
    assert difference(area(before, 250, 18, 160, 26), area(after, 250, 18, 160, 26)) > 0.05
    assert "APPROVED" in pdfium_text(out, 1)
    if pages > 1:  # Nothing else on the page changes
        area(after, 240, 10, 180, 40)[:] = area(before, 240, 10, 180, 40)
        assert difference(before, after) == 0
    green = area(render(out, pages, 2), 262, 402, 96, 36)
    assert (green == [0, 170, 0]).all()


ALL_SHAPES: list[dict[str, object]] = [
    {"type": "rectangle", "x": 300, "y": 300, "width": 60, "height": 40, "color": "#ff0000",
     "lineWidth": 4},
    {"type": "circle", "x": 300, "y": 300, "width": 60, "height": 40, "strokeColor": "#ff0000"},
    {"type": "line", "x": 300, "y": 300, "width": 60, "height": 40, "strokeColor": "#ff0000"},
    {"type": "arrow", "x1": 300, "y1": 300, "x2": 360, "y2": 340, "strokeColor": "#ff0000"},
    {"type": "freehand", "points": [[300, 300], [330, 340], [360, 300]], "strokeColor": "#f00"},
    {"type": "rectangle", "x": 300, "y": 300, "width": 60, "height": 40, "asAnnotation": True,
     "strokeColor": "#ff0000", "fillColor": "#ffeeee"},
    {"type": "highlight", "x": 300, "y": 300, "width": 60, "height": 40, "color": "#ff0000"},
    {"type": "underline", "x": 300, "y": 300, "width": 60, "height": 40, "color": "#ff0000"},
    {"type": "strikeout", "x": 300, "y": 300, "width": 60, "height": 40, "color": "#ff0000"},
]


@pytest.mark.parametrize("name", ["report.pdf", "inherited.pdf"])
@pytest.mark.parametrize("shape", ALL_SHAPES, ids=lambda s: f"{s['type']}-{len(s)}")
def test_every_shape_is_visible_at_its_place_real_files(
    name: str, shape: dict[str, object], tmp_path: Path
) -> None:
    out = tmp_path / "out.pdf"
    run("edit-pdf", real(name), out, operations=[{**shape, "page": 2}])
    assert_valid_output(out, 3, {2: marker(2)})
    before, after = render(real(name), 2, 2), render(out, 2, 2)
    rows, columns = np.where(np.abs(before.astype(int) - after.astype(int)).max(axis=2) > 24)
    assert len(rows) > 50
    assert 290 * 2 <= columns.min() and columns.max() <= 371 * 2
    assert 290 * 2 <= rows.min() and rows.max() <= 351 * 2
    assert columns.max() - columns.min() > 55 * 2


@pytest.mark.parametrize("name", ["report.pdf", "inherited.pdf"])
def test_insert_picture_real_files(name: str, tmp_path: Path) -> None:
    out, buffer = tmp_path / "out.pdf", io.BytesIO()
    picture = Image.new("RGBA", (100, 50), (0, 0, 0, 0))
    picture.paste((200, 0, 0, 255), (0, 0, 50, 50))
    picture.save(buffer, "PNG")
    run("edit-pdf", real(name), out, operations=[{
        "type": "image", "page": 1, "x": 300, "y": 300, "width": 100,
        "imageBase64": base64.b64encode(buffer.getvalue()).decode(),
    }])
    assert_valid_output(out, 3)
    image = render(out, 1, 2)
    assert (area(image, 302, 302, 45, 45) == [200, 0, 0]).all()
    assert (area(image, 352, 302, 45, 45) == 255).all()  # The clear half stays clear


def test_replace_text_real_files(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("edit-pdf", real("report.pdf"), out, operations=[
        {"type": "replace_text", "page": 2, "searchText": "Line 3 of", "replaceText": "Row 33 of"}
    ])
    assert_valid_output(out, 3, {2: ["Row 33 of page 2", marker(2)]})
    assert "Line 3 of" not in page_text(out, 2)
    for name in ("embedded_font.pdf", "scan.pdf", "report.pdf"):
        with pytest.raises(ToolError) as error:
            run("edit-pdf", real(name), tmp_path / "bad.pdf", operations=[
                {"type": "replace_text", "page": 1, "searchText": "Zebra", "replaceText": "Yak"}
            ])
        assert error.value.code == "TEXT_NOT_REPLACEABLE"


def test_edit_refuses_wrong_values(tmp_path: Path) -> None:
    text = {"type": "text", "page": 1, "text": "x"}
    for operations in ([], [{"type": "teleport", "page": 1}], [{**text, "page": 4}],
                       [{**text, "x": 9000}], [{**text, "text": " "}], [{**text, "color": "red;"}],
                       [{**text, "fontSize": 5000}], [{"type": "freehand", "page": 1}],
                       [{"type": "image", "page": 1, "imagePath": "/etc/passwd"}], ["x"]):
        with pytest.raises(ToolError) as error:
            run("edit-pdf", real("report.pdf"), tmp_path / "out.pdf", operations=operations)
        assert error.value.code == "INVALID_PARAMETERS"


# ---- Forms ----


@pytest.mark.parametrize("flatten", [False, True])
def test_pdf_forms_real_files(flatten: bool, tmp_path: Path) -> None:
    source = real("form.pdf")
    fields = {f.name: f for f in PdfFormEngine.inspect_forms(source.read_bytes()).fields}
    assert {n: f.fieldType for n, f in fields.items()} == {
        "full_name": "text", "agree": "checkbox", "country": "dropdown",
    }
    assert set(fields["country"].options) == {"India", "Norway", "Peru"}
    out = tmp_path / "out.pdf"
    run("pdf-forms", source, out, flatten=flatten,
        formValues={"full_name": "Meena Kumar", "agree": True, "country": "Norway"})
    assert_valid_output(out, 1, {1: [marker(1), "Meena Kumar", "Norway"] if flatten
                                 else marker(1)})
    before, after = render(source, 1, 2), render(out, 1, 2)
    # Letter is 612 x 792 points. Fields sit at y=670, 622 and 570 from the bottom.
    for box in ((162, 100, 260, 120), (160, 150, 180, 170), (162, 200, 230, 220)):
        place = (box[0] / 612, box[1] / 792, box[2] / 612, box[3] / 792)
        assert dark(after, place) > 0.005
        assert difference(before[box[1] * 2:box[3] * 2, box[0] * 2:box[2] * 2],
                          after[box[1] * 2:box[3] * 2, box[0] * 2:box[2] * 2]) > 0.01
    assert 0 < difference(before, after) < 0.05
    result = PdfFormEngine.inspect_forms(out.read_bytes())
    if flatten:
        assert result.fieldCount == 0
    else:
        values = {f.name: f.value for f in result.fields}
        assert values == {"full_name": "Meena Kumar", "agree": True, "country": "Norway"}


def make_big_form(path: Path, rotate: int = 0) -> None:
    canvas = Canvas(str(path), pagesize=(400, 400), invariant=1)
    form = canvas.acroForm
    base = {"borderColor": black, "fillColor": lightyellow, "forceBorder": True}
    canvas.drawString(20, 380, "FORM-MARKER")
    form.textfield(name="notes", x=20, y=250, width=160, height=100, fieldFlags="multiline",
                   fontSize=10, **base)
    form.textfield(name="code", x=200, y=320, width=120, height=24, maxlen=6, fontSize=12,
                   fieldFlags="comb", **base)
    form.textfield(name="fixed", x=200, y=280, width=120, height=24, value="LOCKED",
                   fieldFlags="readOnly", **base)
    form.textfield(name="needed", x=200, y=240, width=120, height=24, fieldFlags="required",
                   **base)
    form.listbox(name="fruit", x=20, y=150, width=100, height=60, fontSize=10, value="apple",
                 options=[("Apple", "apple"), ("Pear", "pear"), ("Fig", "fig")], **base)
    form.radio(name="size", value="small", x=200, y=180, selected=True, **base)
    form.radio(name="size", value="large", x=240, y=180, selected=False, **base)
    canvas.save()
    if rotate:
        with pikepdf.open(path, allow_overwriting_input=True) as pdf:
            pdf.pages[0].obj.Rotate = rotate
            pdf.save(path)


@pytest.mark.parametrize("rotate", [0, 90])
def test_all_field_types_real_files(rotate: int, tmp_path: Path) -> None:
    source, filled, flat = tmp_path / "in.pdf", tmp_path / "filled.pdf", tmp_path / "flat.pdf"
    make_big_form(source, rotate)
    kinds = {f.name: f.fieldType for f in PdfFormEngine.inspect_forms(source.read_bytes()).fields}
    assert kinds == {"notes": "text", "code": "text", "fixed": "text", "needed": "text",
                     "fruit": "listbox", "size": "radio"}
    values = {"notes": "First line\nவணக்கம் " + "word " * 12, "code": "AB12", "needed": "yes",
              "fruit": "Pear", "size": "large"}
    run("pdf-forms", source, filled, fieldValues=values)
    run("pdf-forms", source, flat, fieldValues=values, flatten=True)
    assert_valid_output(filled, 1, {1: "FORM-MARKER"})
    assert_valid_output(flat, 1, {1: ["FORM-MARKER", "First line", "LOCKED"]})
    saved = {f.name: f.value for f in PdfFormEngine.inspect_forms(filled.read_bytes()).fields}
    assert saved["fruit"] == "Pear" and saved["size"] == "large" and saved["code"] == "AB12"
    assert saved["notes"].startswith("First line\nவணக்கம்")
    # A flattened page looks like the filled form. PDFium smooths the edges of letters in form
    # fields a little differently, so compare the average of 4 x 4 dots.
    small = [
        render(p, 1, 2).reshape(200, 4, 200, 4, 3).mean(axis=(1, 3, 4)) for p in (filled, flat)
    ]
    assert np.abs(small[0] - small[1]).max() < 12
    assert "/AcroForm" not in pikepdf.open(flat).Root


def test_forms_refuse_wrong_values(tmp_path: Path) -> None:
    source = tmp_path / "in.pdf"
    make_big_form(source)
    good = {"needed": "x"}
    for values, words in (
        ({"nope": "x"}, "Unknown form field"), ({**good, "fixed": "x"}, "read-only"),
        ({**good, "fruit": "Kiwi"}, "Invalid option"), ({"notes": "x"}, "missing values: needed"),
        ({**good, "code": "1234567"}, "may have 6 characters"), ({**good, "size": "huge"},
                                                                 "Invalid option"),
        ({**good, "notes": ["x"]}, "must be text"), ({}, "at least one value"),
    ):
        with pytest.raises(ToolError, match=words):
            run("pdf-forms", source, tmp_path / "out.pdf", fieldValues=values)
    with pytest.raises(ToolError) as error:
        run("pdf-forms", real("report.pdf"), tmp_path / "out.pdf", fieldValues=good)
    assert error.value.code == "NO_FORM_FIELDS"
