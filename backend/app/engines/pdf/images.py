"""Safe image decoding, page rendering, and placing images on PDF pages."""

import io
import zlib
from pathlib import Path
from typing import Any

import pikepdf
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from pikepdf import Name, Pdf
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from app.core.config import settings
from app.engines.pdf.document import ToolError

FORMATS = ("JPEG", "PNG", "WEBP", "BMP")
Image.MAX_IMAGE_PIXELS = settings.MAX_IMAGE_PIXELS


def decode_image(data: bytes, keep_transparency: bool = False) -> tuple[Image.Image, bool]:
    """Decode an image the way it is meant to be seen: upright and on white.

    Returns the image (mode L or RGB) and whether it is unchanged from a JPEG file, so the
    original compressed data can be used as it is. With `keep_transparency` an image that has
    transparent parts comes back as RGBA instead.
    """
    try:
        image = Image.open(io.BytesIO(data), formats=FORMATS)
        if image.width * image.height > settings.MAX_IMAGE_PIXELS:
            raise ToolError("The image is too large.", "IMAGE_TOO_LARGE")
        image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as err:
        raise ToolError("The image is too large.", "IMAGE_TOO_LARGE") from err
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as err:
        if isinstance(err, ToolError):
            raise
        raise ToolError(
            "The file is not a readable JPG, PNG, WebP or BMP image.", "INVALID_IMAGE"
        ) from err
    original = image.format == "JPEG" and image.mode in ("L", "RGB")
    orientation = image.getexif().get(0x0112, 1)
    profile = image.info.get("icc_profile")
    if orientation != 1:
        image = ImageOps.exif_transpose(image)
        original = False
    if image.mode in ("RGBA", "LA", "PA", "La", "RGBa") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        if keep_transparency:
            return rgba, False
        image = Image.new("RGB", rgba.size, "white")
        image.paste(rgba, mask=rgba.getchannel("A"))
    elif image.mode.startswith("I") or image.mode == "F":
        image = image.convert("I").point(lambda v: v * (1 / 257)).convert("L")
    if profile:
        converted = _to_srgb(image, profile)
        if converted is not None:
            image, original = converted, False
    if image.mode not in ("L", "RGB"):
        image = image.convert("L" if image.mode == "1" else "RGB")
    return image, original


def _to_srgb(image: Image.Image, profile: bytes) -> Image.Image | None:
    """Convert colours of a wide-gamut image, or None if it is sRGB already."""
    try:
        source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
        details: Any = source
        if "sRGB" in str(details.profile.profile_description):
            return None
        target = ImageCms.createProfile("sRGB")
        result = ImageCms.profileToProfile(image, source, target, outputMode="RGB")
        return result if isinstance(result, Image.Image) else None
    except (ImageCms.PyCMSError, OSError, ValueError):
        return None


def image_stream(pdf: Pdf, image: Image.Image, jpeg: bytes | None = None) -> pikepdf.Stream:
    """Make an image object. Uses the given JPEG data, or stores the pixels without loss."""
    stream = pdf.make_stream(b"")
    if jpeg is not None:
        stream.write(jpeg, filter=Name.DCTDecode)
    else:
        stream.write(zlib.compress(image.tobytes(), 6), filter=Name.FlateDecode)
    stream.Type, stream.Subtype = Name.XObject, Name.Image
    stream.Width, stream.Height = image.size
    stream.ColorSpace = Name.DeviceGray if image.mode == "L" else Name.DeviceRGB
    stream.BitsPerComponent = 8
    return stream


def jpeg_bytes(image: Image.Image, quality: int) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


class Renderer:
    """Renders pages of a PDF, including form fields and annotations."""

    def __init__(self, source: Path | bytes, password: str | None = None) -> None:
        try:
            self.pdf = pdfium.PdfDocument(source, password=password)
            self.pdf.init_forms()
        except pdfium.PdfiumError as err:
            raise ToolError("The PDF cannot be displayed.", "INVALID_PDF") from err

    def __enter__(self) -> "Renderer":
        return self

    def __exit__(self, *_: object) -> None:
        self.pdf.close()

    def image(self, index: int, dpi: float) -> Image.Image:
        page: Any = self.pdf[index]
        try:
            width, height = page.get_size()
            pixels = (width * dpi / 72) * (height * dpi / 72)
            if pixels > settings.MAX_IMAGE_PIXELS:
                raise ToolError(
                    f"Page {index + 1} is too large at {dpi:g} DPI. Choose a lower DPI.",
                    "IMAGE_TOO_LARGE",
                )
            image: Image.Image = page.render(scale=dpi / 72).to_pil().convert("RGB")
            return image
        except pdfium.PdfiumError as err:
            raise ToolError(f"Page {index + 1} cannot be displayed.", "INVALID_PDF") from err
        finally:
            page.close()

    def size(self, index: int) -> tuple[float, float]:
        page: Any = self.pdf[index]
        try:
            width, height = page.get_size()
            return float(width), float(height)
        finally:
            page.close()

    def has_images(self) -> bool:
        kinds = [pdfium_c.FPDF_PAGEOBJ_IMAGE]
        return any(
            any(True for _ in page.get_objects(filter=kinds, max_depth=5)) for page in self.pdf
        )

    def text(self, index: int) -> str:
        page: Any = self.pdf[index]
        try:
            text_page = page.get_textpage()
            try:
                return str(text_page.get_text_bounded())
            finally:
                text_page.close()
        finally:
            page.close()
