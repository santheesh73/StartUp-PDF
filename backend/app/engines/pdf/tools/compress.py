"""Compress PDF."""

import shutil
import zlib
from pathlib import Path
from typing import Any

import pikepdf
from pikepdf import Array, Dictionary, Name, Pdf
from PIL import Image

from app.core.config import settings
from app.engines.pdf.document import (
    InvalidParameters,
    complete_trailer,
    dictionaries,
    number,
    open_document,
)
from app.engines.pdf.images import jpeg_bytes
from app.engines.pdf.pages import visible_box

# Profile -> (resolution limit for images, JPEG quality)
PROFILES = {"high_quality": (300, 88), "recommended": (150, 75), "maximum": (100, 50)}


def _is_damaged(source: Path) -> bool:
    with open_document(source, allow_damaged=True) as pdf:
        problems = pdf.check_pdf_syntax()
        return bool(problems or pdf.get_warnings())


def compress(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    profile = str(parameters.get("profile") or "recommended").lower()
    if profile == "custom":
        dpi = number(parameters, "targetDpi", 150, 72, 600)
        quality = int(number(parameters, "imageQuality", 75, 10, 100))
    elif profile in PROFILES:
        dpi, quality = PROFILES[profile]
    else:
        raise InvalidParameters("'profile' must be recommended, high_quality, maximum or custom.")
    source = inputs[0]
    before = source.stat().st_size
    applied = ["Compressed the text and drawing data"]
    with open_document(source) as pdf:
        count = len(pdf.pages)
        signed = has_signatures(pdf)
        if parameters.get("downsampleImages", True) is not False:
            changed = _shrink_images(pdf, dpi, quality)
            if changed:
                applied.append(f"Reduced {changed} image(s)")
        if parameters.get("stripMetadata"):
            for name in ("/Metadata", "/PieceInfo"):
                if name in pdf.Root:
                    del pdf.Root[name]
            if "/Info" in pdf.trailer:
                del pdf.trailer["/Info"]
            applied.append("Removed the document information")
        for page in pdf.pages:
            if "/Thumb" in page.obj:
                del page.obj["/Thumb"]
        pdf.remove_unreferenced_resources()
        output.parent.mkdir(parents=True, exist_ok=True)
        pikepdf.settings.set_flate_compression_level(9)
        complete_trailer(pdf)
        pdf.save(
            output,
            compress_streams=True,
            recompress_flate=True,
            object_stream_mode=pikepdf.ObjectStreamMode.generate,
        )
    after = output.stat().st_size
    warnings = []
    reduced = after < before
    if not reduced and _is_damaged(source):
        # Never return a damaged file, so keep the rewritten one
        applied = ["Rewrote the damaged file"]
        warnings.append("The file was damaged and has been rewritten. It did not become smaller.")
    elif not reduced:
        shutil.copyfile(source, output)
        after, applied = before, []
        warnings.append("This file cannot be made smaller. The result is the original file.")
    elif signed:
        warnings.append("The digital signature in the file is no longer valid.")
    return {
        "pageCount": count, "profile": profile, "reduced": reduced,
        "originalSizeBytes": before, "optimizedSizeBytes": after, "bytesSaved": before - after,
        "percentChange": round((after - before) / before * 100, 2),
        "operationsApplied": applied, "hasSignatures": signed, "warnings": warnings,
    }


def has_signatures(pdf: Pdf) -> bool:
    return any(o.get("/FT") == Name.Sig and "/V" in o for o in dictionaries(pdf))


def _shrink_images(pdf: Pdf, dpi: float, quality: int) -> int:
    """Re-encode images that have more pixels than their largest page can show."""
    images: dict[tuple[int, int], tuple[Any, float]] = {}
    masks: set[tuple[int, int]] = set()
    for page in pdf.pages:
        x0, y0, x1, y1 = visible_box(page)
        longest = max(x1 - x0, y1 - y0) * float(page.obj.get("/UserUnit", 1))
        for image in _images(page.obj.get("/Resources") or page.resources, set()):
            old = images.get(image.objgen, (image, 0.0))[1]
            images[image.objgen] = (image, max(old, longest))
            for name in ("/SMask", "/Mask"):
                if isinstance(image.get(name), pikepdf.Stream):
                    masks.add(image[name].objgen)
    return sum(
        _shrink(image, longest * dpi / 72, quality)
        for key, (image, longest) in images.items() if key not in masks
    )


def _images(resources: Any, seen: set[tuple[int, int]]) -> list[Any]:
    found: list[Any] = []
    if not isinstance(resources, Dictionary):
        return found
    xobjects = resources.get("/XObject")
    for value in xobjects.values() if isinstance(xobjects, Dictionary) else []:
        if not isinstance(value, pikepdf.Stream) or value.objgen in seen:
            continue
        seen.add(value.objgen)
        if value.get("/Subtype") == Name.Image:
            found.append(value)
        else:
            found += _images(value.get("/Resources"), seen)
    return found


def _shrink(stream: Any, limit: float, quality: int) -> bool:
    if (
        stream.get("/BitsPerComponent") != 8
        or stream.get("/ImageMask")
        or "/Decode" in stream
        or isinstance(stream.get("/Mask"), Array)
        or _channels(stream.get("/ColorSpace")) is None
    ):
        return False
    width, height = int(stream.Width), int(stream.Height)
    if width * height > settings.MAX_IMAGE_PIXELS or min(width, height) < 16:
        return False
    try:
        image = pikepdf.PdfImage(stream).as_pil_image()
    except (pikepdf.PdfError, NotImplementedError, ValueError, OSError, TypeError, zlib.error):
        return False
    if image.mode != {1: "L", 3: "RGB"}[_channels(stream.ColorSpace) or 3]:
        return False
    scale = limit / max(width, height)
    if scale < 0.9:
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        image = image.resize(size, Image.Resampling.LANCZOS)
    data = jpeg_bytes(image, quality)
    if len(data) > 0.9 * len(stream.read_raw_bytes()):
        return False
    space = stream.ColorSpace
    if "/DecodeParms" in stream:
        del stream["/DecodeParms"]
    stream.write(data, filter=Name.DCTDecode)
    stream.Width, stream.Height = image.size
    stream.ColorSpace = space
    return True


def _channels(space: Any) -> int | None:
    """Number of colour channels of a simple colour space, else None."""
    if space in (Name.DeviceGray, Name.CalGray):
        return 1
    if space == Name.DeviceRGB:
        return 3
    if isinstance(space, Array) and len(space) == 2:
        if space[0] == Name.CalGray:
            return 1
        if space[0] == Name.CalRGB:
            return 3
        if space[0] == Name.ICCBased:
            count = int(space[1].get("/N", 0))
            return count if count in (1, 3) else None
    return None
