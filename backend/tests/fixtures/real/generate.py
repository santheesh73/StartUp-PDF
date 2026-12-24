"""Create the real test files in `files/`. Run: python tests/fixtures/real/generate.py

Needs ReportLab, pikepdf, Pillow and, for libreoffice.pdf, LibreOffice.
"""

import io
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import pikepdf
from pikepdf import Array, Dictionary, Name, OutlineItem, String
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

BACKEND = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BACKEND))

from tests.fixtures.real import FILES, OWNER_PASSWORD, PASSWORD, marker, secret  # noqa: E402

FONTS = BACKEND / "app" / "assets" / "fonts"
TAMIL = "வணக்கம் தமிழ் ஆவணம்"
SCAN_WORDS = [["INVOICE", "Quarterly", "statement"], ["Delivery", "address", "confirmed"]]


def photo(width: int = 240, height: int = 160) -> Image.Image:
    """A picture with four distinct corners, so orientation can be checked."""
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    w, h = width // 2, height // 2
    draw.rectangle([0, 0, w, h], fill=(220, 30, 30))
    draw.rectangle([w, 0, width, h], fill=(30, 160, 60))
    draw.rectangle([0, h, w, height], fill=(30, 70, 210))
    draw.rectangle([w, h, width, height], fill=(240, 200, 40))
    return img


def text_pages(
    path: Path, font: str = "Helvetica", size: tuple[float, float] = A4, image: bool = True
) -> None:
    c = canvas.Canvas(str(path), pagesize=size, pageCompression=1, invariant=1)
    c.setTitle("Quarterly report")
    c.setAuthor("Test Generator")
    width, height = size
    for page in (1, 2, 3):
        c.setFont(font, 22)
        c.drawString(72, height - 90, f"Chapter {page}: {marker(page)}")
        c.setFont(font, 12)
        for row in range(12):
            c.drawString(72, height - 130 - row * 18, f"Line {row + 1} of page {page} has text.")
        c.drawString(72, height - 380, f"Account {secret(page)} is confidential.")
        c.setStrokeColorRGB(0.1, 0.2, 0.6)
        c.rect(72, height - 480, 160, 60)
        if image and page == 1:
            c.drawImage(ImageReader(photo()), 300, height - 520, width=180, height=120)
        c.showPage()
    c.save()


def save(pdf: pikepdf.Pdf, name: str, **options: object) -> None:
    pdf.save(FILES / name, deterministic_id="encryption" not in options, **options)


def make_libreoffice() -> None:
    from docx import Document

    soffice = shutil.which("soffice")
    if not soffice:
        print("LibreOffice is missing: keeping the committed libreoffice.pdf")
        return
    with tempfile.TemporaryDirectory() as tmp:
        doc = Document()
        for page in (1, 2, 3):
            doc.add_heading(f"Chapter {page}: {marker(page)}", level=1)
            doc.add_paragraph(f"This is ordinary text on page {page}.")
            doc.add_paragraph(f"Account {secret(page)} is confidential.")
            table = doc.add_table(rows=2, cols=2, style="Table Grid")
            for r, row in enumerate(table.rows):
                for k, cell in enumerate(row.cells):
                    cell.text = f"Cell {r + 1}{k + 1}"
            if page < 3:
                doc.add_page_break()
        source = Path(tmp) / "libreoffice.docx"
        doc.save(str(source))
        options = (
            'pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},'
            '"ExportBookmarks":{"type":"boolean","value":"true"}}'
        )
        subprocess.run(
            [soffice, f"-env:UserInstallation=file://{tmp}/profile", "--headless",
             "--convert-to", options, "--outdir", str(FILES), str(source)],
            check=True, capture_output=True, timeout=120,
        )


def make_inherited() -> None:
    """Page size, rotation and resources live only in the page tree root."""
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "a.pdf"
        text_pages(source, size=(500, 700), image=False)
        with pikepdf.open(source) as pdf:
            root = pdf.Root.Pages
            root.MediaBox = Array([0, 0, 500, 700])
            root.Rotate = 90
            root.Resources = pdf.pages[0].obj.Resources
            for page in pdf.pages:
                for key in ("/MediaBox", "/Rotate", "/Resources", "/CropBox"):
                    if key in page.obj:
                        del page.obj[key]
            save(pdf, "inherited.pdf", object_stream_mode=pikepdf.ObjectStreamMode.disable)


def make_scan() -> None:
    font = ImageFont.truetype(str(FONTS / "NotoSans-Regular.ttf"), 64)
    c = canvas.Canvas(str(FILES / "scan.pdf"), pagesize=A4, invariant=1)
    for words in SCAN_WORDS:
        page = Image.new("L", (1240, 1754), 255)
        draw = ImageDraw.Draw(page)
        for i, word in enumerate(words):
            draw.text((160, 260 + i * 220), word, font=font, fill=10)
        buffer = io.BytesIO()
        page.save(buffer, "JPEG", quality=80)
        buffer.seek(0)
        c.drawImage(ImageReader(buffer), 0, 0, width=A4[0], height=A4[1])
        c.showPage()
    c.save()


def make_encrypted() -> None:
    kinds = {
        "encrypted_aes256.pdf": pikepdf.Encryption(user=PASSWORD, owner=OWNER_PASSWORD, R=6),
        "encrypted_aes128.pdf": pikepdf.Encryption(user=PASSWORD, owner=OWNER_PASSWORD, R=4),
        "encrypted_rc4.pdf": pikepdf.Encryption(
            user=PASSWORD, owner=OWNER_PASSWORD, R=3, aes=False, metadata=False
        ),
    }
    for name, encryption in kinds.items():
        with pikepdf.open(FILES / "report.pdf") as pdf:
            save(pdf, name, encryption=encryption)


def make_links() -> None:
    """Bookmarks, links, a named destination and accessibility tags that point to pages."""
    with pikepdf.open(FILES / "report.pdf") as pdf:
        pages = [p.obj for p in pdf.pages]
        with pdf.open_outline() as outline:
            for i in range(3):
                item = OutlineItem(f"Chapter {i + 1} {marker(i + 1)}", i)
                item.children.append(OutlineItem(f"Detail {secret(i + 1)}", i))
                outline.root.append(item)
        for i, page in enumerate(pages):
            links = [
                Dictionary(
                    Type=Name.Annot, Subtype=Name.Link, Border=Array([0, 0, 1]),
                    Rect=Array([72, 60 + 30 * n, 200, 80 + 30 * n]),
                    **({"Dest": Array([target, Name.Fit])} if n % 2 == 0 else
                       {"A": Dictionary(S=Name.GoTo, D=Array([target, Name.Fit]))}),
                )
                for n, target in enumerate(pages) if n != i
            ]
            page.Annots = Array([pdf.make_indirect(link) for link in links])
        names = Array([])
        for i, page in enumerate(pages):
            names.extend([String(f"dest{i + 1}"), Array([page, Name.Fit])])
        pdf.Root.Names = Dictionary(Dests=Dictionary(Names=names))
        root = pdf.make_indirect(Dictionary(Type=Name.StructTreeRoot))
        root.K = Array([
            pdf.make_indirect(Dictionary(
                Type=Name.StructElem, S=Name.P, P=root, Pg=page, K=0,
                ActualText=String(f"Tag text {secret(i + 1)}"),
            ))
            for i, page in enumerate(pages)
        ])
        pdf.Root.StructTreeRoot = root
        pdf.Root.MarkInfo = Dictionary(Marked=True)
        save(pdf, "links.pdf")


def make_tamil() -> None:
    pdfmetrics.registerFont(TTFont("Tamil", str(FONTS / "NotoSansTamil-Regular.ttf")))
    c = canvas.Canvas(str(FILES / "tamil.pdf"), pagesize=A4, invariant=1)
    for page in (1, 2):
        c.setFont("Tamil", 24)
        c.drawString(72, 740, TAMIL, shaping=True)
        c.setFont("Helvetica", 14)
        c.drawString(72, 690, marker(page))
        c.showPage()
    c.save()
    shutil.copy(FILES / "tamil.pdf", FILES / "தமிழ் ஆவணம்.pdf")


def make_form() -> None:
    c = canvas.Canvas(str(FILES / "form.pdf"), pagesize=letter, invariant=1)
    c.setFont("Helvetica", 14)
    c.drawString(72, 720, f"Application form {marker(1)}")
    form = c.acroForm
    c.drawString(72, 680, "Name")
    form.textfield(name="full_name", x=160, y=670, width=220, height=24, value="")
    c.drawString(72, 630, "Agree")
    form.checkbox(name="agree", x=160, y=622, size=20, checked=False)
    c.drawString(72, 580, "Country")
    form.choice(
        name="country", x=160, y=570, width=140, height=24,
        options=["India", "Norway", "Peru"], value="India",
    )
    c.showPage()
    c.save()


def make_damaged() -> None:
    data = (FILES / "report.pdf").read_bytes()
    # Cut off the end: cross-reference table, trailer and a little of the last objects are gone
    (FILES / "truncated.pdf").write_bytes(data[: data.rindex(b"xref\n", 0, len(data) - 40) - 10])
    lines = data.split(b"\n")
    start = lines.index(b"xref")
    for i in range(start + 3, start + 9):
        lines[i] = b"0000099999 00000 n "
    (FILES / "damaged_xref.pdf").write_bytes(b"\n".join(lines))


def make_hostile() -> None:
    (FILES / "freeze.pdf").write_bytes(b"%PDF-1.7\n" + b"1 0 obj " * 40000 + b"\n%%EOF")
    # 600 MB of spaces, compressed twice
    packer = zlib.compressobj(9)
    chunk = b" " * (1 << 20)
    once = b"".join(packer.compress(chunk) for _ in range(600)) + packer.flush()
    twice = zlib.compress(once, 9)
    pdf = pikepdf.new()
    pdf.add_blank_page(page_size=(612, 792))
    stream = pdf.make_stream(b"")
    stream.write(twice, filter=Array([Name.FlateDecode, Name.FlateDecode]))
    pdf.pages[0].obj.Contents = stream
    save(pdf, "bomb.pdf", compress_streams=False,
         stream_decode_level=pikepdf.StreamDecodeLevel.none)


def make_attachment() -> None:
    """The secret also hides in metadata, an annotation and an attached file."""
    with pikepdf.open(FILES / "report.pdf") as pdf:
        pdf.docinfo["/Subject"] = f"About {secret(2)}"
        with pdf.open_metadata() as meta:
            meta["dc:description"] = f"About {secret(2)}"
        pdf.attachments["notes.txt"] = f"Attached {secret(2)}".encode()
        pdf.pages[1].obj.Annots = Array([pdf.make_indirect(Dictionary(
            Type=Name.Annot, Subtype=Name.Text, Rect=Array([400, 700, 420, 720]),
            Contents=String(f"Comment about {secret(2)}"),
        ))])
        save(pdf, "attachment.pdf")


def main() -> None:
    FILES.mkdir(exist_ok=True)
    text_pages(FILES / "report.pdf")
    pdfmetrics.registerFont(TTFont("Noto", str(FONTS / "NotoSans-Regular.ttf")))
    text_pages(FILES / "embedded_font.pdf", font="Noto")
    make_libreoffice()
    make_inherited()
    make_scan()
    with pikepdf.open(FILES / "report.pdf") as pdf:
        save(pdf, "object_streams.pdf", object_stream_mode=pikepdf.ObjectStreamMode.generate)
    make_encrypted()
    make_links()
    make_tamil()
    make_form()
    make_damaged()
    make_hostile()
    make_attachment()


if __name__ == "__main__":
    main()
