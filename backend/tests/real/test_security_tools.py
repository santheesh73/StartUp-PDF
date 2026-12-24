"""Protect, unlock, repair and redact."""

import io
from pathlib import Path

import pikepdf
import pytest
from PIL import Image

from app.engines.pdf.document import ToolError
from tests.fixtures.real import (
    ENCRYPTED,
    OWNER_PASSWORD,
    PASSWORD,
    THREE_PAGE_TEXT,
    marker,
    real,
    secret,
)
from tests.real.helpers import (
    assert_valid_output,
    dark,
    difference,
    leaks,
    page_text,
    pdfium_text,
    read_image,
    render,
    run,
)

SUITABLE = [*THREE_PAGE_TEXT, "form.pdf", "scan.pdf", "tamil.pdf", "attachment.pdf"]
PAGES = {"form.pdf": 1, "scan.pdf": 2, "tamil.pdf": 2}


# ---- Protect and Unlock ----


@pytest.mark.parametrize("name", SUITABLE)
def test_protect_and_unlock_real_files(name: str, tmp_path: Path) -> None:
    locked, opened = tmp_path / "locked.pdf", tmp_path / "opened.pdf"
    pages = PAGES.get(name, 3)
    result = run("protect-pdf", real(name), locked, password="pässwörd-7")
    assert result["algorithm"] == "AES-256"
    assert_valid_output(locked, pages, password="pässwörd-7")
    with pikepdf.open(locked, password="pässwörd-7") as pdf:
        assert (pdf.encryption.R, pdf.encryption.V, pdf.encryption.bits) == (6, 5, 256)
        assert pdf.encryption.stream_method == pikepdf.models.EncryptionMethod.aesv3
        assert not pdf.owner_password_matched
    for wrong in ("", "password-7"):
        with pytest.raises(pikepdf.PasswordError):
            pikepdf.open(locked, password=wrong)
    with pikepdf.open(real(name)) as pdf:
        info = pdf.docinfo.values() if "/Info" in pdf.trailer else []
        texts = [str(v) for v in info if isinstance(v, pikepdf.String)]
    raw = locked.read_bytes()
    for text in [*texts, marker(1), secret(1)]:
        assert len(text) < 4 or text.encode() not in raw
    assert b"<x:xmpmeta" not in raw

    run("unlock-pdf", locked, opened, password="pässwörd-7")
    assert_valid_output(opened, pages)
    with pikepdf.open(opened) as pdf:
        assert not pdf.is_encrypted
    for page in range(1, pages + 1):
        assert difference(render(opened, page), render(real(name), page)) == 0


def test_protect_title_is_unreadable_real_files(tmp_path: Path) -> None:
    source, out = tmp_path / "in.pdf", tmp_path / "out.pdf"
    with pikepdf.open(real("report.pdf")) as pdf:
        pdf.docinfo["/Title"] = "Payroll-ZQXJ"
        with pdf.open_metadata() as meta:
            meta["dc:title"] = "Payroll-ZQXJ"
        pdf.save(source)
    run("protect-pdf", source, out, password="secret")
    assert b"Payroll" not in out.read_bytes()
    with pikepdf.open(out, password="secret") as pdf:
        assert pdf.docinfo["/Title"] == "Payroll-ZQXJ"


def test_protect_permissions_real_files(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("protect-pdf", real("report.pdf"), out, password="open", ownerPassword="own",
        permissions={"canPrint": False, "canCopy": False, "canModify": False})
    with pikepdf.open(out, password="open") as pdf:
        assert pdf.allow.print_lowres is pdf.allow.print_highres is False
        assert pdf.allow.extract is pdf.allow.modify_other is False
        assert pdf.allow.modify_form is pdf.allow.accessibility is True
        assert not pdf.owner_password_matched
    with pikepdf.open(out, password="own") as pdf:
        assert pdf.owner_password_matched


def test_protect_refuses_bad_input(tmp_path: Path) -> None:
    for parameters in [
        {}, {"password": ""}, {"password": "x" * 128}, {"password": "x", "permissions": {"a": 1}},
        {"password": "x", "ownerPassword": "x", "permissions": {"canCopy": False}},
    ]:
        with pytest.raises(ToolError) as error:
            run("protect-pdf", real("report.pdf"), tmp_path / "out.pdf", **parameters)
        assert error.value.code == "INVALID_PARAMETERS"


@pytest.mark.parametrize("password", [PASSWORD, OWNER_PASSWORD])
@pytest.mark.parametrize("name", ENCRYPTED)
def test_unlock_real_files(name: str, password: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    run("unlock-pdf", real(name), out, password=password)
    assert_valid_output(out, 3, {n: marker(n) for n in (1, 2, 3)})
    with pikepdf.open(out) as pdf:
        assert not pdf.is_encrypted
    assert difference(render(out, 1), render(real(name), 1, password=password)) == 0


@pytest.mark.parametrize("name", ENCRYPTED)
def test_unlock_wrong_password_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    for password, code in (("wrong", "WRONG_PASSWORD"), ("", "PASSWORD_REQUIRED")):
        with pytest.raises(ToolError) as error:
            run("unlock-pdf", real(name), out, password=password)
        assert error.value.code == code
        assert not out.exists()


def test_unlock_without_protection(tmp_path: Path) -> None:
    with pytest.raises(ToolError) as error:
        run("unlock-pdf", real("report.pdf"), tmp_path / "out.pdf", password="x")
    assert error.value.code == "NOT_ENCRYPTED"


# ---- Repair ----


def test_repair_damaged_real_files(tmp_path: Path) -> None:
    for name in ("damaged_xref.pdf", "truncated.pdf"):
        out = tmp_path / name
        result = run("repair-pdf", real(name), out)
        assert result["damageFound"] is True
        assert_valid_output(out, 3)
        for page in set(range(1, 4)) - set(result["emptyPages"]):
            assert marker(page) in page_text(out, page)
            assert difference(render(out, page), render(real("report.pdf"), page)) < 0.12
        assert len(result["emptyPages"]) <= 1
    out = tmp_path / "damaged_xref.pdf"
    for page in (1, 2, 3):
        assert difference(render(out, page), render(real("report.pdf"), page)) == 0


@pytest.mark.parametrize("name", SUITABLE)
def test_repair_keeps_good_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    result = run("repair-pdf", real(name), out)
    assert result["damageFound"] is False
    assert "No damage" in result["warnings"][0]
    pages = PAGES.get(name, 3)
    assert_valid_output(out, pages)
    for page in range(1, pages + 1):
        assert difference(render(out, page), render(real(name), page)) == 0


def test_repair_hopeless_files(tmp_path: Path) -> None:
    for name, data in {
        "a.pdf": b"%PDF-1.7\n" + b"garbage " * 500, "b.pdf": b"hello",
        "c.pdf": real("report.pdf").read_bytes()[:300],
        "freeze.pdf": real("freeze.pdf").read_bytes(),
    }.items():
        source, out = tmp_path / name, tmp_path / f"out-{name}"
        source.write_bytes(data)
        with pytest.raises(ToolError) as error:
            run("repair-pdf", source, out)
        assert error.value.code == "REPAIR_FAILED"
        assert not out.exists()


# ---- Redact ----


@pytest.mark.parametrize("name", [*THREE_PAGE_TEXT, "attachment.pdf"])
def test_redact_text_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    result = run("redact-pdf", real(name), out, targetText=secret(2))
    assert_valid_output(out, 3, {1: marker(1), 3: [marker(3), secret(3)]})
    assert leaks(out, secret(2)) == []
    assert secret(2).encode("utf-16-be") not in b"".join(decoded(out))
    assert result["redactedPages"] == [2]
    assert result["textMatches"] >= 1
    before, after = render(real(name), 2, 2), render(out, 2, 2)
    assert before.shape == after.shape
    assert 0.001 < difference(before, after) < 0.06
    assert pdfium_text(out, 2).strip() == ""  # The page holds no text at all any more
    for page in (1, 3):
        assert difference(render(real(name), page), render(out, page)) == 0
    if name == "attachment.pdf":
        assert result["attachmentsRemoved"] == 1
        with pikepdf.open(out) as pdf:
            assert len(pdf.attachments) == 0


def decoded(path: Path) -> list[bytes]:
    with pikepdf.open(path) as pdf:
        return [o.read_bytes() for o in pdf.objects
                if isinstance(o, pikepdf.Stream) and o.get("/Subtype") != "/Image"]


@pytest.mark.parametrize("name", THREE_PAGE_TEXT)
def test_redact_covers_the_right_place_real_files(name: str, tmp_path: Path) -> None:
    """Reading the redacted page with OCR shows that only the secret is covered."""
    out = tmp_path / "out.pdf"
    run("redact-pdf", real(name), out, targetText=secret(1))
    text = read_image(render(out, 1, 3))
    assert "ZQXJ" not in text and "SECRET" not in text
    assert "confidential" in text and "Account" in text


def test_redact_regions_real_files(tmp_path: Path) -> None:
    for name in ("report.pdf", "inherited.pdf", "scan.pdf"):
        out = tmp_path / name
        pages = PAGES.get(name, 3)
        result = run("redact-pdf", real(name), out,
                     regions=[{"page": 1, "x": 50, "y": 60, "width": 200, "height": 100}])
        assert result["redactedPages"] == [1]
        assert_valid_output(out, pages)
        after = render(out, 1)
        height, width = after.shape[:2]
        assert dark(after, (52 / width, 62 / height, 248 / width, 158 / height)) == 1
        assert pdfium_text(out, 1).strip() == ""
        for page in range(2, pages + 1):
            assert difference(render(real(name), page), render(out, page)) == 0


def test_redact_nothing_found_real_files(tmp_path: Path) -> None:
    for name, scans in (("report.pdf", []), ("scan.pdf", [1, 2])):
        out = tmp_path / name
        with pytest.raises(ToolError) as error:
            run("redact-pdf", real(name), out, targetText="INVOICE 12345")
        assert error.value.code == "NO_MATCHES_FOUND"
        assert error.value.details["pagesWithoutText"] == scans
        assert ("OCR" in error.value.message) == bool(scans)
        assert not out.exists()


def test_redact_form_values_real_files(tmp_path: Path) -> None:
    filled, out = tmp_path / "filled.pdf", tmp_path / "out.pdf"
    with pikepdf.open(real("form.pdf")) as pdf:
        for field in pdf.acroform.fields:
            if field.fully_qualified_name == "full_name":
                field.value = pikepdf.String("Asha SECRET-9")
        pdf.generate_appearance_streams()
        pdf.save(filled)
    assert leaks(filled, "SECRET-9")
    run("redact-pdf", filled, out, targetText="SECRET-9")
    assert_valid_output(out, 1)
    assert leaks(out, "SECRET-9") == []


def test_redact_only_hidden_text_real_files(tmp_path: Path) -> None:
    """Text that is only in a bookmark, a tag and the metadata is removed too."""
    source, out = tmp_path / "in.pdf", tmp_path / "out.pdf"
    with pikepdf.open(real("links.pdf")) as pdf:
        pdf.docinfo["/Keywords"] = "Projekt Müller"
        with pdf.open_metadata() as meta:
            meta["dc:subject"] = {"Projekt Müller"}
        with pdf.open_outline() as outline:
            outline.root[0].title = "About MÜLLER"
        pdf.save(source)
    result = run("redact-pdf", source, out, targetText="müller", sanitizeMetadata=False)
    assert result["redactedPages"] == []
    assert_valid_output(out, 3, {1: marker(1)})
    for form in ("Müller", "MÜLLER"):
        assert leaks(out, form) == []
        assert form.encode("utf-16-be") not in b"".join(decoded(out))
    with pikepdf.open(out) as pdf, pdf.open_outline() as outline:
        assert outline.root[0].title == "About "


def custom_page(content: bytes, path: Path, **extra: object) -> Path:
    pdf = pikepdf.new()
    font = pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                              BaseFont=pikepdf.Name.Helvetica)
    pdf.add_blank_page(page_size=(400, 400))
    pdf.pages[0].obj.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(F1=font))
    pdf.pages[0].obj.Contents = pdf.make_stream(content)
    pdf.save(path)
    return path


@pytest.mark.parametrize("content", [
    b"BT /F1 12 Tf 50 300 Td (Agent Maria) Tj 0 -14 Td (Lopez left) Tj ET",
    b"BT /F1 12 Tf 50 300 Td (Agent M A R I A L O P E Z left) Tj ET",
    b"BT /F1 12 Tf 50 300 Td [(Agent Ma) -20 (ria Lo) 15 (pez)] TJ ET",
    b"BT 3 Tr /F1 12 Tf 50 300 Td (Agent Maria Lopez) Tj ET",
    b"BT /F1 12 Tf 0 1 -1 0 200 50 Tm (Agent Maria Lopez) Tj ET",
    b"BT 1 1 1 rg /F1 12 Tf 50 300 Td (maria  LOPEZ) Tj ET",
], ids=["two-lines", "spaced", "kerned", "invisible", "vertical", "white"])
def test_redact_difficult_text(content: bytes, tmp_path: Path) -> None:
    source, out = custom_page(content, tmp_path / "in.pdf"), tmp_path / "out.pdf"
    result = run("redact-pdf", source, out, targetText="Maria Lopez")
    assert result["redactedPages"] == [1]
    assert pdfium_text(out, 1).strip() == "" and page_text(out, 1).strip() == ""
    joined = b"".join(decoded(out)).lower()
    for part in (b"maria", b"lopez", b"m a r"):
        assert part not in joined


def test_redact_hidden_copy_in_page_code(tmp_path: Path) -> None:
    content = b"/Span <</ActualText (Maria Lopez)>> BDC BT /F1 12 Tf 50 300 Td (xxxx) Tj ET EMC"
    source, out = custom_page(content, tmp_path / "in.pdf"), tmp_path / "out.pdf"
    run("redact-pdf", source, out, terms=["Maria Lopez"])
    assert leaks(out, "Maria") == []


def test_redact_text_that_cannot_be_located_is_refused(tmp_path: Path) -> None:
    content = b"/Private <</Note (Maria Lopez)>> DP BT /F1 12 Tf 50 300 Td (Maria Lopez) Tj ET"
    source, out = custom_page(content, tmp_path / "in.pdf"), tmp_path / "out.pdf"
    with pikepdf.open(source, allow_overwriting_input=True) as pdf:
        # A second page where the name is only in the drawing commands
        pdf.pages.append(pdf.pages[0])
        pdf.pages[1].obj.Contents = pdf.make_stream(b"/Private <</Note (Maria Lopez)>> DP")
        pdf.save(source)
    with pytest.raises(ToolError) as error:
        run("redact-pdf", source, out, terms=["Maria Lopez"])
    assert error.value.code == "REDACTION_VERIFICATION_FAILED"
    assert not out.exists()


def test_redact_bad_input(tmp_path: Path) -> None:
    for parameters in [
        {}, {"targetText": "  "}, {"regions": [{"x": 1, "y": 1, "width": 5, "height": 5}]},
        {"regions": [{"page": 9, "x": 1, "y": 1, "width": 5, "height": 5}]},
        {"regions": [{"page": 1, "x": 9000, "y": 1, "width": 5, "height": 5}]},
    ]:
        with pytest.raises(ToolError) as error:
            run("redact-pdf", real("report.pdf"), tmp_path / "out.pdf", **parameters)
        assert error.value.code == "INVALID_PARAMETERS"


# Phase 7 review: places where a copy of the text survived

TERM = "ZEBRA-4711"


def _camera_picture() -> bytes:
    data, picture = io.BytesIO(), Image.new("RGB", (64, 64), "blue")
    notes = picture.getexif()
    notes[0x010E] = TERM
    picture.save(data, "JPEG", exif=notes, comment=TERM.encode())
    return data.getvalue()


def _with_copy(place: str, path: Path) -> None:
    """The report with the term on page 1, and a copy of it in a hidden place on page 2."""
    with pikepdf.open(real("report.pdf")) as pdf:
        font = next(iter(pdf.pages[0].resources.Font.keys()))
        pdf.pages[0].contents_add(pdf.make_stream(
            f"BT {font} 12 Tf 60 60 Td ({TERM}) Tj ET".encode()
        ))
        page = pdf.pages[1]
        if place == "link":
            page.obj.Annots = pikepdf.Array([pdf.make_indirect(pikepdf.Dictionary(
                Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.Link, Rect=[0, 0, 9, 9],
                A=pikepdf.Dictionary(
                    S=pikepdf.Name.URI, URI="https://example.com/?q=ZEBRA%2D4711"
                ),
            ))])
        elif place == "camera data":
            picture = pdf.make_stream(
                _camera_picture(), Type=pikepdf.Name.XObject, Subtype=pikepdf.Name.Image,
                Width=64, Height=64, ColorSpace=pikepdf.Name.DeviceRGB, BitsPerComponent=8,
                Filter=pikepdf.Name.DCTDecode,
            )
            page.add_resource(picture, pikepdf.Name.XObject, pikepdf.Name.Photo)
            page.contents_add(pdf.make_stream(b"q 50 0 0 50 10 10 cm /Photo Do Q"))
        else:
            page.add_resource(
                pikepdf.Dictionary(A=1), pikepdf.Name.Properties, pikepdf.Name(f"/{TERM}")
            )
            page.contents_add(pdf.make_stream(f"/Span /{TERM} BDC EMC".encode()))
        pdf.save(path)


@pytest.mark.parametrize("place", ["link", "camera data"])
def test_redact_finds_copies_in_links_and_pictures(place: str, tmp_path: Path) -> None:
    source, out = tmp_path / "in.pdf", tmp_path / "out.pdf"
    _with_copy(place, source)
    before = render(source, 2)
    run("redact-pdf", source, out, terms=[TERM])
    data = out.read_bytes()
    with pikepdf.open(out) as pdf:
        for obj in pdf.objects:
            data += obj.read_raw_bytes() if isinstance(obj, pikepdf.Stream) else obj.unparse()
    assert b"ZEBRA" not in data
    assert difference(before, render(out, 2)) == 0


def test_redact_refuses_a_copy_that_it_cannot_remove(tmp_path: Path) -> None:
    source, out = tmp_path / "in.pdf", tmp_path / "out.pdf"
    _with_copy("name", source)
    with pytest.raises(ToolError) as error:
        run("redact-pdf", source, out, terms=[TERM])
    assert error.value.code == "REDACTION_VERIFICATION_FAILED"
    assert not out.exists()
