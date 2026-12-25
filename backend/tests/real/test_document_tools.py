"""OCR, images, compress, compare and sign."""

import base64
import io
import subprocess
import zipfile
from pathlib import Path

import numpy as np
import pikepdf
import pytest
from PIL import Image

from app.core.config import settings
from app.engines.pdf.document import ToolError
from app.engines.security.signatures import PdfSignatureEngine
from tests.fixtures.real import THREE_PAGE_TEXT, marker, real
from tests.fixtures.real.generate import SCAN_WORDS, photo
from tests.real.helpers import (
    assert_valid_output,
    difference,
    page_text,
    pdfium_text,
    read_image,
    render,
    run,
)

SUITABLE = [*THREE_PAGE_TEXT, "form.pdf", "scan.pdf", "tamil.pdf", "attachment.pdf"]
PAGES = {"form.pdf": 1, "scan.pdf": 2, "tamil.pdf": 2}

# ---- OCR ----


def test_ocr_scan_real_files(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    assert pdfium_text(real("scan.pdf"), 1).strip() == ""
    result = run("ocr-pdf", real("scan.pdf"), out, language="eng")
    assert result["recognizedPages"] == [1, 2]
    assert_valid_output(out, 2)
    for page in (1, 2):
        assert np.array_equal(render(out, page, 2), render(real("scan.pdf"), page, 2))
        for text in (pdfium_text(out, page), page_text(out, page)):
            # Tesseract can mistake a large "s" for a capital letter
            assert text.lower().split() == [w.lower() for w in SCAN_WORDS[page - 1]]


def test_ocr_text_lies_on_the_words_real_files(tmp_path: Path) -> None:
    """Also on a rotated page, the invisible words cover the visible ones."""
    turned, out = tmp_path / "turned.pdf", tmp_path / "out.pdf"
    with pikepdf.open(real("scan.pdf")) as pdf:
        # The picture is stored sideways and the page is turned to show it upright
        page = pdf.pages[0]
        x0, y0, x1, y1 = (float(v) for v in page.mediabox)
        page.contents_add(f"q 0 1 -1 0 {y1 - y0} 0 cm\n".encode(), prepend=True)
        page.contents_add(b"\nQ")
        page.obj.MediaBox = pikepdf.Array([0, 0, y1 - y0, x1 - x0])
        page.obj.Rotate = 90
        pdf.save(turned)
    assert difference(render(turned, 1), render(real("scan.pdf"), 1)) < 0.01
    for source in (real("scan.pdf"), turned):
        run("ocr-pdf", source, out)
        redacted = tmp_path / "redacted.pdf"
        run("redact-pdf", out, redacted, targetText=SCAN_WORDS[0][0])
        words = read_image(render(redacted, 1, 3)).lower()
        assert SCAN_WORDS[0][0].lower() not in words
        assert SCAN_WORDS[0][1].lower() in words and SCAN_WORDS[0][2].lower() in words


def test_ocr_tamil_real_files(tmp_path: Path) -> None:
    scan, out = tmp_path / "scan.pdf", tmp_path / "out.pdf"
    picture = tmp_path / "page.png"
    Image.fromarray(render(real("tamil.pdf"), 1, 3)).save(picture)
    run("jpg-to-pdf", picture, scan)
    run("ocr-pdf", scan, out, language="tam+eng")
    text = pdfium_text(out, 1)
    assert sum("\u0b80" <= c <= "\u0bff" for c in text) > 10


def test_ocr_refuses_real_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "out.pdf"

    def code(**parameters: object) -> str:
        name = str(parameters.pop("name", "scan.pdf"))
        with pytest.raises(ToolError) as error:
            run("ocr-pdf", real(name), out, **parameters)
        assert not out.exists()
        return error.value.code

    assert code(name="report.pdf") == "TEXT_LAYER_EXISTS"
    assert code(language="xyz") == "OCR_LANGUAGE_UNAVAILABLE"
    assert code(language="../../etc") == "INVALID_PARAMETERS"
    # The browser must not be able to supply the text itself
    monkeypatch.setenv("PATH", "/nonexistent")
    assert code(recognizedTexts={"1": "fake"}) == "OCR_ENGINE_UNAVAILABLE"


def test_ocr_empty_scan(tmp_path: Path) -> None:
    picture, scan = tmp_path / "blank.png", tmp_path / "scan.pdf"
    Image.new("RGB", (800, 1000), "white").save(picture)
    run("jpg-to-pdf", picture, scan)
    with pytest.raises(ToolError) as error:
        run("ocr-pdf", scan, tmp_path / "out.pdf")
    assert error.value.code == "NO_TEXT_RECOGNIZED"


# ---- Images ----


@pytest.mark.parametrize("name", [*SUITABLE, "தமிழ் ஆவணம்.pdf"])
def test_pdf_to_jpg_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out"
    pages = PAGES.get(name, 2 if name.startswith("த") else 3)
    result = run("pdf-to-jpg", real(name), out, dpi=144, quality=90)
    images = []
    if pages == 1:
        assert result["outputFormat"] == "jpg"
        images.append(Image.open(out))
    else:
        assert result["outputFormat"] == "zip"
        with zipfile.ZipFile(out) as archive:
            names = archive.namelist()
            assert names == [f"page_{n:03d}.jpg" for n in range(1, pages + 1)]
            images = [Image.open(io.BytesIO(archive.read(n))) for n in names]
    for number, image in enumerate(images, start=1):
        assert image.format == "JPEG"
        expected = render(real(name), number, 2)
        assert difference(np.asarray(image.convert("RGB")), expected) < 0.005


def test_pdf_to_jpg_selected_page_real_files(tmp_path: Path) -> None:
    out = tmp_path / "out"
    assert run("pdf-to-jpg", real("report.pdf"), out, page=2)["outputFormat"] == "jpg"
    assert run("pdf-to-jpg", real("report.pdf"), out, pages="1,3")["pages"] == [1, 3]


def make_images(folder: Path) -> dict[str, Path]:
    base = photo()
    clear = base.convert("RGBA")
    clear.paste((0, 0, 0, 0), (0, 0, 60, 60))
    exif = Image.Exif()
    exif[0x0112] = 6  # Stored sideways, as phones do
    files: dict[str, tuple[Image.Image, dict[str, object]]] = {
        "rgb.png": (base, {}), "rgba.png": (clear, {}), "grey.png": (base.convert("L"), {}),
        "palette.png": (base.convert("P"), {}), "bits.png": (base.convert("1"), {}),
        "deep.png": (base.convert("L").convert("I").point(lambda v: v * 257).convert("I;16"), {}),
        "plain.jpg": (base, {"quality": 95}), "grey.jpg": (base.convert("L"), {"quality": 95}),
        "phone.jpg": (base.transpose(Image.Transpose.ROTATE_90), {"quality": 95, "exif": exif}),
        "cmyk.jpg": (base.convert("CMYK"), {"quality": 95}),
        "photo.webp": (base, {"lossless": True}), "photo.bmp": (base, {}),
    }
    paths = {}
    for name, (image, options) in files.items():
        paths[name] = folder / name
        image.save(paths[name], **options)
    return paths


def test_images_to_pdf_match_the_source_real_files(tmp_path: Path) -> None:
    paths = make_images(tmp_path)
    for tool in ("jpg-to-pdf", "scan-to-pdf"):
        out = tmp_path / "out.pdf"
        run(tool, list(paths.values()), out)
        assert_valid_output(out, len(paths))
        for page, name in enumerate(paths, start=1):
            expected = photo()
            if name == "rgba.png":
                expected.paste("white", (0, 0, 60, 60))
            if "grey" in name or name == "deep.png":
                expected = expected.convert("L").convert("RGB")
            if name in ("bits.png",):
                expected = Image.open(paths[name]).convert("RGB")
            shown = render(out, page, 150 / 72)
            assert abs(shown.shape[0] - expected.height) <= 1, name
            assert abs(shown.shape[1] - expected.width) <= 1, name
            shown = shown[:expected.height, :expected.width]
            pair = [np.asarray(shown).astype(float), np.asarray(expected).astype(float)]
            if name == "bits.png":  # Single dots blur, so compare the average of 8 x 8 dots
                pair = [a.reshape(20, 8, 30, 8, 3).mean(axis=(1, 3)) for a in pair]
            delta = np.abs(pair[0] - pair[1]).mean()
            assert delta < (26 if name == "palette.png" else 12), (name, delta)


def test_images_with_margin_and_page_size_real_files(tmp_path: Path) -> None:
    paths, out = make_images(tmp_path), tmp_path / "out.pdf"
    run("jpg-to-pdf", paths["rgb.png"], out, pageSize="a4", margin=36)
    shape = render(out, 1).shape
    assert shape[0] < shape[1]  # A wide picture gets a wide page
    assert (render(out, 1)[:30] > 250).all()


def test_scan_to_pdf_with_ocr_real_files(tmp_path: Path) -> None:
    picture, out = tmp_path / "scan.png", tmp_path / "out.pdf"
    Image.fromarray(render(real("scan.pdf"), 1, 2)).save(picture)
    run("scan-to-pdf", picture, out, ocr=True)
    assert_valid_output(out, 1, {1: SCAN_WORDS[0][:2]})
    assert list(tmp_path.glob("*.scan.pdf")) == []


def test_bad_images_are_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "out.pdf"
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 200)
    gif = tmp_path / "picture.gif"
    photo().save(gif)
    for path in (broken, gif):
        with pytest.raises(ToolError) as error:
            run("jpg-to-pdf", path, out)
        assert error.value.code == "INVALID_IMAGE"
    monkeypatch.setattr(settings, "MAX_IMAGE_PIXELS", 1000)
    with pytest.raises(ToolError) as error:
        run("jpg-to-pdf", make_images(tmp_path)["rgb.png"], out)
    assert error.value.code == "IMAGE_TOO_LARGE"


def test_only_safe_pillow_parts_are_used() -> None:
    """CVE-2026-137940 has no fixed Pillow release yet, so the affected module stays unused."""
    import app

    for path in Path(app.__file__).parent.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "ImageMath" not in text, path
    from app.engines.pdf.images import FORMATS

    assert set(FORMATS) == {"JPEG", "PNG", "WEBP", "BMP"}


# ---- Compress ----


@pytest.mark.parametrize("name", SUITABLE)
def test_compress_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    pages = PAGES.get(name, 3)
    result = run("compress-pdf", real(name), out)
    before, after = real(name).stat().st_size, out.stat().st_size
    assert after <= before
    assert result["optimizedSizeBytes"] == after
    assert result["reduced"] == (after < before)
    if not result["reduced"]:
        assert out.read_bytes() == real(name).read_bytes()
        assert "cannot be made smaller" in result["warnings"][0]
    assert_valid_output(out, pages, {1: marker(1)} if name in THREE_PAGE_TEXT else None)
    for page in range(1, pages + 1):
        assert difference(render(out, page), render(real(name), page)) < 0.01


def test_compress_large_photo_real_files(tmp_path: Path) -> None:
    rng = np.random.default_rng(1)
    noise = rng.integers(0, 30, (2400, 3200, 3), dtype=np.uint8)
    big = Image.fromarray(np.asarray(photo().resize((3200, 2400))) // 2 + noise)
    picture, source, out = tmp_path / "p.png", tmp_path / "in.pdf", tmp_path / "out.pdf"
    big.save(picture, compress_level=1)
    run("jpg-to-pdf", picture, source, pageSize="a4")
    sizes = {}
    for profile in ("high_quality", "recommended", "maximum"):
        result = run("compress-pdf", source, out, profile=profile)
        sizes[profile] = result["optimizedSizeBytes"]
        assert_valid_output(out, 1)
        delta = np.abs(render(out, 1).astype(int) - render(source, 1).astype(int)).mean()
        assert delta < 8
    assert source.stat().st_size / 5 > sizes["high_quality"] > sizes["recommended"]
    assert sizes["recommended"] > sizes["maximum"]


# ---- Compare ----


@pytest.mark.parametrize("name", SUITABLE)
def test_compare_same_file_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    result = run("compare-pdf", [real(name), real(name)], out)
    assert result["overallSimilarityPercent"] == 100
    assert result["identicalPagesCount"] == PAGES.get(name, 3)
    with pikepdf.open(out) as pdf:
        assert_valid_output(out, len(pdf.pages), {1: "PDF comparison report"})


def test_compare_changes_real_files(tmp_path: Path) -> None:
    changed, out = tmp_path / "changed.pdf", tmp_path / "out.pdf"
    run("edit-pdf", real("report.pdf"), changed, operations=[
        {"type": "text", "page": 2, "text": "Brand new sentence", "x": 80, "y": 500,
         "width": 300, "height": 30},
        {"type": "rectangle", "page": 3, "x": 300, "y": 600, "width": 100, "height": 50,
         "fillColor": "#ff0000"},
    ])
    result = run("compare-pdf", [real("report.pdf"), changed], out)
    assert (result["identicalPagesCount"], result["modifiedPagesCount"]) == (1, 2)
    assert_valid_output(out, 3, {
        1: "PDF comparison report", 2: "Brand new sentence", 3: "The text is the same",
    })
    for page in (2, 3):  # Both pages show the changed area with a red outline
        image = render(out, page, 2).astype(int)
        red = (image[..., 0] > 180) & (image[..., 1] < 80) & (image[..., 2] < 80)
        assert red.sum() > 100


def test_compare_inserted_page_real_files(tmp_path: Path) -> None:
    longer, out = tmp_path / "longer.pdf", tmp_path / "out.pdf"
    run("merge-pdf", [real("tamil.pdf"), real("report.pdf")], longer)
    result = run("compare-pdf", [real("report.pdf"), longer], out)
    assert (result["identicalPagesCount"], result["addedPagesCount"]) == (3, 2)
    assert result["modifiedPagesCount"] == result["removedPagesCount"] == 0


# ---- Sign ----


def poppler_check(path: Path) -> str:
    done = subprocess.run(["pdfsig", str(path)], capture_output=True, text=True, timeout=60)
    return done.stdout


@pytest.mark.parametrize("name", SUITABLE)
def test_sign_digitally_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    pages = PAGES.get(name, 3)
    result = run("sign-pdf", real(name), out, mode="digital", signerName="Asha Raman",
                 reason="Approved", visualSignature={"page": 1, "x": 40, "y": 60, "width": 150,
                                                     "height": 50})
    assert result["identityStatus"] == "identity not verified"
    assert_valid_output(out, pages, {1: marker(1)} if name in THREE_PAGE_TEXT else None)
    assert out.read_bytes().startswith(real(name).read_bytes())  # Nothing is rewritten
    report = poppler_check(out)
    assert report.count("Signature is Valid.") == 1, report
    assert "Total document signed" in report
    before, after = render(real(name), 1, 2), render(out, 1, 2)
    height, width = before.shape[:2]
    area = (40 * 2 / width, 60 * 2 / height, 190 * 2 / width, 110 * 2 / height)
    left, top, right, bottom = area
    part = (slice(int(top * height), int(bottom * height)),
            slice(int(left * width), int(right * width)))
    assert difference(before[part], after[part]) > 0.02
    after[part] = before[part]
    assert difference(before, after) == 0

    data = bytearray(out.read_bytes())
    data[len(real(name).read_bytes()) // 2] ^= 1
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(data)
    assert "Signature is Valid." not in poppler_check(broken)
    try:
        check = PdfSignatureEngine.verify_signatures(bytes(data))
    except ToolError:
        return
    assert not check.hasValidSignatures


def test_signing_twice_keeps_the_first_signature_real_files(tmp_path: Path) -> None:
    once, twice = tmp_path / "once.pdf", tmp_path / "twice.pdf"
    run("sign-pdf", real("report.pdf"), once, mode="digital", signerName="First")
    run("sign-pdf", once, twice, mode="digital", signerName="Second")
    assert poppler_check(twice).count("Signature is Valid.") == 2
    check = PdfSignatureEngine.verify_signatures(twice.read_bytes())
    assert [s.signerName for s in check.signatures] == ["First", "Second"]
    assert all(s.isValid and s.isSelfSigned and not s.identityVerified for s in check.signatures)


def test_sign_with_own_certificate_real_files(tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    cert, key = PdfSignatureEngine.generate_test_certificate("Owner")
    other, _ = PdfSignatureEngine.generate_test_certificate("Other")
    run("sign-pdf", real("report.pdf"), out, mode="digital", certPem=cert.decode(),
        keyPem=key.decode())
    assert "Owner" in poppler_check(out)
    for parameters in ({"certPem": other.decode(), "keyPem": key.decode()},
                       {"certPem": "x", "keyPem": "y"}):
        with pytest.raises(ToolError) as error:
            run("sign-pdf", real("report.pdf"), tmp_path / "bad.pdf", mode="digital",
                **parameters)
        assert error.value.code == "SIGNING_FAILED"


@pytest.mark.parametrize("name", SUITABLE)
def test_sign_visually_real_files(name: str, tmp_path: Path) -> None:
    out = tmp_path / "out.pdf"
    pages = PAGES.get(name, 3)
    picture = Image.new("RGBA", (200, 80), (0, 0, 0, 0))
    picture.paste((10, 20, 120, 255), (20, 30, 180, 50))
    buffer = io.BytesIO()
    picture.save(buffer, "PNG")
    for visual in (
        {"signerName": "ஆஷா Raman"},
        {"signatureType": "image", "imageBase64": base64.b64encode(buffer.getvalue()).decode()},
    ):
        run("sign-pdf", real(name), out, visualSignature={
            **visual, "page": pages, "x": 40, "y": 60, "width": 150, "height": 60})
        assert_valid_output(out, pages)
        before, after = render(real(name), pages, 2), render(out, pages, 2)
        part = (slice(120, 240), slice(80, 380))
        assert difference(before[part], after[part]) > 0.02
        after[part] = before[part]
        assert difference(before, after) == 0


def test_sign_outside_of_the_page_is_refused(tmp_path: Path) -> None:
    for visual in ({"page": 9}, {"x": 5000}, {"signerName": ""}, {"imageBase64": "%%%"}):
        with pytest.raises(ToolError):
            run("sign-pdf", real("report.pdf"), tmp_path / "out.pdf",
                visualSignature={"signerName": "A", **visual})



@pytest.mark.parametrize("name", ["truncated.pdf", "damaged_xref.pdf"])
def test_compress_never_returns_a_damaged_file(tmp_path: Path, name: str) -> None:
    out = tmp_path / "out.pdf"
    try:
        pages = run("compress-pdf", real(name), out)["pageCount"]
    except ToolError as err:
        assert err.code == "INVALID_PDF" and not out.exists()
    else:
        assert_valid_output(out, pages)
