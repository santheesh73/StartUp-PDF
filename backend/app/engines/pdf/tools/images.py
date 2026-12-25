"""PDF to JPG, JPG to PDF and Scan to PDF."""

import zipfile
from pathlib import Path
from typing import Any

from pikepdf import Array, Dictionary, Name, Page, Pdf

from app.core.config import settings
from app.engines.pdf.document import InvalidParameters, number, open_document, save_document
from app.engines.pdf.images import Renderer, decode_image, image_stream, jpeg_bytes
from app.engines.pdf.pages import parse_pages

PAGE_SIZES = {"a4": (595.28, 841.89), "letter": (612.0, 792.0)}


def pdf_to_jpg(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    dpi = number(parameters, "dpi", 150, 36, 600)
    quality = int(number(parameters, "quality", 85, 20, 95))
    with open_document(inputs[0]) as pdf:
        total = len(pdf.pages)
    chosen = parse_pages(parameters.get("pages") or parameters.get("page"), total)
    if not chosen:
        raise InvalidParameters("Choose at least one page.")
    result = {
        "pageCount": len(chosen), "totalPages": total, "dpi": dpi,
        "pages": [i + 1 for i in chosen],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with Renderer(inputs[0]) as renderer:
        if len(chosen) == 1:
            image = renderer.image(chosen[0], dpi)
            output.write_bytes(jpeg_bytes(image, quality))
            return {**result, "width": image.width, "height": image.height, "outputFormat": "jpg"}
        with zipfile.ZipFile(output, "w", zipfile.ZIP_STORED) as archive:
            for index in chosen:
                data = jpeg_bytes(renderer.image(index, dpi), quality)
                archive.writestr(f"page_{index + 1:03d}.jpg", data)
    return {**result, "outputFormat": "zip"}


def images_to_pdf(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    """One page per image. By default the page takes the shape of the image."""
    margin = number(parameters, "margin", 0, 0, 200)
    size_name = str(parameters.get("pageSize") or "fit").lower()
    if size_name != "fit" and size_name not in PAGE_SIZES:
        raise InvalidParameters("'pageSize' must be fit, a4 or letter.")
    if len(inputs) > settings.MAX_PAGES_PER_JOB:
        raise InvalidParameters("Too many images.")
    with Pdf.new() as pdf:
        for path in inputs:
            data = path.read_bytes()
            image, original = decode_image(data)
            if original:
                jpeg: bytes | None = data
            elif data[:2] == b"\xff\xd8":
                jpeg = jpeg_bytes(image, 92)
            else:
                jpeg = None
            # 150 pixels per inch gives a photo or scan a natural page size
            scale = min(72 / 150, (14400 - 2 * margin) / max(image.size))
            width, height = image.width * scale, image.height * scale
            if size_name == "fit":
                page_width, page_height = width + 2 * margin, height + 2 * margin
            else:
                page_width, page_height = PAGE_SIZES[size_name]
                if image.width > image.height:
                    page_width, page_height = page_height, page_width
                scale = min((page_width - 2 * margin) / image.width,
                            (page_height - 2 * margin) / image.height)
                width, height = image.width * scale, image.height * scale
            page = Dictionary(
                Type=Name.Page,
                MediaBox=Array([0, 0, round(page_width, 3), round(page_height, 3)]),
                Resources=Dictionary(XObject=Dictionary(Im0=image_stream(pdf, image, jpeg))),
                Contents=pdf.make_stream(
                    f"q {width:.3f} 0 0 {height:.3f} {(page_width - width) / 2:.3f} "
                    f"{(page_height - height) / 2:.3f} cm /Im0 Do Q".encode()
                ),
            )
            pdf.pages.append(Page(pdf.make_indirect(page)))
        save_document(pdf, output)
        return {"pageCount": len(pdf.pages), "imageCount": len(inputs)}

