"""Pure-Python ISO 32000-1 PDF Page Operations: Merge, Split, Numbers, Watermark, Crop, JPG."""

import io
import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from app.engines.pdf_utils import (
    PdfStructureError,
    extract_objects,
    find_catalog_id,
    resolve_page_ids,
    validate_pdf_header,
)
from app.engines.pdf_utils import (
    serialize_rebuilt_pdf as serialize_pdf,
)


def _remap_references(body: bytes, offset: int) -> bytes:
    """Shift all indirect object references `N G R` by `offset`."""
    if offset == 0:
        return body
    return re.sub(
        rb"\b(\d+)\s+(\d+)\s+R\b",
        lambda m: f"{int(m.group(1)) + offset} {m.group(2).decode('ascii')} R".encode("ascii"),
        body,
    )


def _parse_page_indices(pages_param: Any, page_count: int) -> list[int]:
    """Parse 1-based page selection (int, list, or range string) into 0-based indices."""
    if not pages_param:
        return list(range(page_count))
    indices: list[int] = []
    if isinstance(pages_param, list):
        for item in pages_param:
            p = int(item)
            if p < 1 or p > page_count:
                raise ValueError(f"Page number {p} out of range (1-{page_count}).")
            if (p - 1) not in indices:
                indices.append(p - 1)
    elif isinstance(pages_param, str):
        for part in pages_param.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a_s, b_s = part.split("-", 1)
                a, b = int(a_s.strip()), int(b_s.strip())
                if a < 1 or b > page_count or a > b:
                    raise ValueError(f"Invalid page range '{part}' for {page_count} pages.")
                for p in range(a, b + 1):
                    if (p - 1) not in indices:
                        indices.append(p - 1)
            else:
                p = int(part)
                if p < 1 or p > page_count:
                    raise ValueError(f"Page number {p} out of range (1-{page_count}).")
                if (p - 1) not in indices:
                    indices.append(p - 1)
    else:
        raise ValueError(f"Unsupported pages specification: {pages_param!r}")
    if not indices:
        raise ValueError("No valid pages selected.")
    return indices


def _get_page_box(body: bytes) -> tuple[float, float, float, float]:
    """Extract /CropBox or /MediaBox [x1 y1 x2 y2] from page dict, defaulting to US Letter."""
    for key in (rb"/CropBox", rb"/MediaBox"):
        m = re.search(
            key + rb"\s*\[\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+"
            rb"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\]",
            body,
        )
        if m:
            return (
                float(m.group(1)),
                float(m.group(2)),
                float(m.group(3)),
                float(m.group(4)),
            )
    return (0.0, 0.0, 612.0, 792.0)


def _append_content_stream(
    objects: dict[int, tuple[int, bytes]],
    page_id: int,
    stream_bytes: bytes,
    extra_fonts: bytes = b"",
    extra_extgstate: bytes = b"",
) -> None:
    """Attach an overlay content stream and required Resources to a Page dictionary."""
    next_id = max(objects.keys(), default=10) + 1
    stream_obj = (
        f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
        + stream_bytes
        + b"\nendstream"
    )
    objects[next_id] = (0, stream_obj)

    gen, page_body = objects[page_id]
    # Update /Contents to array [ existing... next_id 0 R ]
    arr_m = re.search(rb"/Contents\s*\[([^\]]*)\]", page_body)
    single_m = re.search(rb"/Contents\s+(\d+)\s+(\d+)\s+R", page_body)
    if arr_m:
        existing_refs = arr_m.group(1).strip()
        new_contents = b"/Contents [ " + existing_refs + f" {next_id} 0 R ]".encode("ascii")
        updated = page_body[: arr_m.start()] + new_contents + page_body[arr_m.end() :]
    elif single_m:
        existing_ref = f"{single_m.group(1).decode('ascii')} {single_m.group(2).decode('ascii')} R"
        new_contents = f"/Contents [ {existing_ref} {next_id} 0 R ]".encode("ascii")
        updated = page_body[: single_m.start()] + new_contents + page_body[single_m.end() :]
    else:
        updated = page_body.rstrip()
        if updated.endswith(b">>"):
            updated = updated[:-2].strip() + f" /Contents {next_id} 0 R >>".encode("ascii")

    # Inject Resources (Font / ExtGState)
    if extra_fonts or extra_extgstate:
        res_parts = []
        if extra_fonts:
            res_parts.append(b"/Font << " + extra_fonts + b" >>")
        if extra_extgstate:
            res_parts.append(b"/ExtGState << " + extra_extgstate + b" >>")
        overlay_res = b" ".join(res_parts)
        if b"/Resources" in updated:
            res_m = re.search(rb"/Resources\s*<<", updated)
            if res_m:
                pos = res_m.end()
                updated = updated[:pos] + b" " + overlay_res + b" " + updated[pos:]
        else:
            updated = updated.rstrip()
            if updated.endswith(b">>"):
                updated = updated[:-2].strip() + b" /Resources << " + overlay_res + b" >> >>"

    objects[page_id] = (gen, updated)


def merge_pdfs(input_paths: list[Path]) -> tuple[bytes, dict[str, Any]]:
    """Merge multiple PDF files sequentially, preserving page order and resources."""
    if len(input_paths) < 2:
        raise ValueError("Merge PDF requires at least 2 input PDF files.")

    merged_objects: dict[int, tuple[int, bytes]] = {}
    all_page_ids: list[int] = []
    # Reserve obj 1 = Catalog, obj 2 = Pages root
    next_offset = 3
    per_doc_counts: list[int] = []

    for path in input_paths:
        raw = path.read_bytes()
        validate_pdf_header(raw)
        objs = extract_objects(raw)
        cat_id = find_catalog_id(objs, raw)
        cat_body = objs[cat_id][1]
        pages_m = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", cat_body)
        pages_root_id = int(pages_m.group(1)) if pages_m else cat_id
        page_ids = resolve_page_ids(objs, pages_root_id)
        if not page_ids:
            raise PdfStructureError(f"Input file '{path.name}' contains 0 pages.")
        per_doc_counts.append(len(page_ids))

        max_local_id = max(objs.keys())
        for oid, (gen, body) in objs.items():
            if oid == cat_id or oid == pages_root_id:
                continue
            remapped_id = oid + next_offset
            remapped_body = _remap_references(body, next_offset)
            if oid in page_ids:
                # Repoint /Parent to unified Pages root (2 0 R)
                if re.search(rb"/Parent\s+\d+\s+\d+\s+R", remapped_body):
                    remapped_body = re.sub(
                        rb"/Parent\s+\d+\s+\d+\s+R", b"/Parent 2 0 R", remapped_body
                    )
                else:
                    remapped_body = remapped_body.rstrip()
                    if remapped_body.endswith(b">>"):
                        remapped_body = remapped_body[:-2].strip() + b" /Parent 2 0 R >>"
            merged_objects[remapped_id] = (gen, remapped_body)

        for pid in page_ids:
            all_page_ids.append(pid + next_offset)

        next_offset += max_local_id + 1

    kids_str = " ".join(f"{pid} 0 R" for pid in all_page_ids)
    merged_objects[1] = (0, b"<< /Type /Catalog /Pages 2 0 R >>")
    merged_objects[2] = (
        0,
        f"<< /Type /Pages /Kids [ {kids_str} ] /Count {len(all_page_ids)} >>".encode("ascii"),
    )

    out_bytes = serialize_pdf(merged_objects, root_id=1)
    return out_bytes, {
        "toolId": "merge-pdf",
        "sourceCount": len(input_paths),
        "pageCount": len(all_page_ids),
        "sourcePageCounts": per_doc_counts,
    }


def split_pdf(content: bytes, parameters: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    """Split/extract configured page range(s) into a valid output PDF."""
    validate_pdf_header(content)
    objs = extract_objects(content)
    cat_id = find_catalog_id(objs, content)
    cat_body = objs[cat_id][1]
    pages_m = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", cat_body)
    pages_root_id = int(pages_m.group(1)) if pages_m else cat_id
    page_ids = resolve_page_ids(objs, pages_root_id)
    page_count = len(page_ids)
    if page_count == 0:
        raise PdfStructureError("Source document has 0 pages.")

    ranges_param = parameters.get("ranges") or parameters.get("pages")
    if isinstance(ranges_param, list) and ranges_param and isinstance(ranges_param[0], list):
        # Take first [start, end] range if nested list provided
        start_p, end_p = int(ranges_param[0][0]), int(ranges_param[0][1])
        ranges_param = f"{start_p}-{end_p}"
    selected_indices = _parse_page_indices(ranges_param, page_count)

    selected_page_ids = [page_ids[i] for i in selected_indices]
    kids_str = " ".join(f"{pid} 0 R" for pid in selected_page_ids)
    p_gen, p_body = objs[pages_root_id]
    new_pages_body = re.sub(rb"/Kids\s*\[[^\]]*\]", f"/Kids [ {kids_str} ]".encode("ascii"), p_body)
    new_pages_body = re.sub(
        rb"/Count\s+\d+", f"/Count {len(selected_page_ids)}".encode("ascii"), new_pages_body
    )
    objs[pages_root_id] = (p_gen, new_pages_body)

    out_bytes = serialize_pdf(objs, root_id=cat_id)
    return out_bytes, {
        "toolId": "split-pdf",
        "originalPageCount": page_count,
        "outputPageCount": len(selected_page_ids),
        "extractedPages": [i + 1 for i in selected_indices],
    }


def add_page_numbers(content: bytes, parameters: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    """Stamp page numbers onto selected PDF pages."""
    validate_pdf_header(content)
    objs = extract_objects(content)
    cat_id = find_catalog_id(objs, content)
    cat_body = objs[cat_id][1]
    pages_m = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", cat_body)
    pages_root_id = int(pages_m.group(1)) if pages_m else cat_id
    page_ids = resolve_page_ids(objs, pages_root_id)
    total = len(page_ids)

    position = str(parameters.get("position", "bottom-center"))
    font_size = max(6, min(72, int(parameters.get("fontSize", 12))))
    start_num = int(parameters.get("startNumber", 1))
    fmt = str(parameters.get("format", "Page {n} of {total}"))
    selected = _parse_page_indices(parameters.get("pages"), total)

    for idx in selected:
        pid = page_ids[idx]
        x1, y1, x2, y2 = _get_page_box(objs[pid][1])
        w = x2 - x1
        num_val = start_num + idx
        label = fmt.replace("{n}", str(num_val)).replace("{total}", str(total))
        escaped = label.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

        if "top" in position:
            ty = y2 - 28.0
        else:
            ty = y1 + 20.0
        if "left" in position:
            tx = x1 + 36.0
        elif "right" in position:
            tx = x2 - 36.0 - (len(label) * font_size * 0.5)
        else:
            tx = x1 + (w / 2.0) - (len(label) * font_size * 0.25)

        stream = f"q BT /F_PN {font_size} Tf 0 0 0 rg {tx:.2f} {ty:.2f} Td ({escaped}) Tj ET Q"
        _append_content_stream(
            objs,
            pid,
            stream.encode("latin-1", errors="replace"),
            extra_fonts=b"/F_PN << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        )

    out_bytes = serialize_pdf(objs, root_id=cat_id)
    return out_bytes, {
        "toolId": "page-numbers",
        "pageCount": total,
        "numberedPages": [i + 1 for i in selected],
        "position": position,
    }


def add_watermark(content: bytes, parameters: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    """Stamp text watermark with opacity and rotation onto PDF pages."""
    validate_pdf_header(content)
    objs = extract_objects(content)
    cat_id = find_catalog_id(objs, content)
    cat_body = objs[cat_id][1]
    pages_m = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", cat_body)
    pages_root_id = int(pages_m.group(1)) if pages_m else cat_id
    page_ids = resolve_page_ids(objs, pages_root_id)
    total = len(page_ids)

    text = str(parameters.get("text", "CONFIDENTIAL")).strip() or "CONFIDENTIAL"
    opacity = max(0.05, min(1.0, float(parameters.get("opacity", 0.3))))
    rotation = float(parameters.get("rotation", 45.0))
    font_size = max(8, min(144, int(parameters.get("fontSize", 48))))
    selected = _parse_page_indices(parameters.get("pages"), total)

    rad = math.radians(rotation)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    for idx in selected:
        pid = page_ids[idx]
        x1, y1, x2, y2 = _get_page_box(objs[pid][1])
        cx = x1 + (x2 - x1) / 2.0
        cy = y1 + (y2 - y1) / 2.0

        stream = (
            f"q /GS_WM gs 0.45 0.45 0.45 rg "
            f"BT /F_WM {font_size} Tf "
            f"{cos_a:.4f} {sin_a:.4f} {-sin_a:.4f} {cos_a:.4f} {cx:.2f} {cy:.2f} Tm "
            f"({escaped}) Tj ET Q"
        )
        _append_content_stream(
            objs,
            pid,
            stream.encode("latin-1", errors="replace"),
            extra_fonts=b"/F_WM << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
            extra_extgstate=(
                f"/GS_WM << /Type /ExtGState /ca {opacity:.2f} /CA {opacity:.2f} >>".encode(
                    "ascii"
                )
            ),
        )

    out_bytes = serialize_pdf(objs, root_id=cat_id)
    return out_bytes, {
        "toolId": "watermark",
        "pageCount": total,
        "watermarkedPages": [i + 1 for i in selected],
        "text": text,
        "opacity": opacity,
        "rotation": rotation,
    }


def crop_pdf(content: bytes, parameters: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    """Apply validated /CropBox geometry to selected pages."""
    validate_pdf_header(content)
    objs = extract_objects(content)
    cat_id = find_catalog_id(objs, content)
    cat_body = objs[cat_id][1]
    pages_m = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", cat_body)
    pages_root_id = int(pages_m.group(1)) if pages_m else cat_id
    page_ids = resolve_page_ids(objs, pages_root_id)
    total = len(page_ids)

    selected = _parse_page_indices(parameters.get("pages"), total)
    explicit_box = parameters.get("cropBox")
    raw_margins = parameters.get("margins")
    margins: dict[str, Any] = raw_margins if isinstance(raw_margins, dict) else {}

    for idx in selected:
        pid = page_ids[idx]
        gen, body = objs[pid]
        mx1, my1, mx2, my2 = _get_page_box(body)

        if isinstance(explicit_box, (list, tuple)) and len(explicit_box) == 4:
            cx1, cy1, cx2, cy2 = (float(v) for v in explicit_box)
        else:
            left = float(margins.get("left", parameters.get("left", 36)))
            bottom = float(margins.get("bottom", parameters.get("bottom", 36)))
            right = float(margins.get("right", parameters.get("right", 36)))
            top = float(margins.get("top", parameters.get("top", 36)))
            cx1, cy1 = mx1 + left, my1 + bottom
            cx2, cy2 = mx2 - right, my2 - top

        if cx2 <= cx1 or cy2 <= cy1:
            raise ValueError(
                f"Invalid crop bounds resulting in non-positive box: [{cx1}, {cy1}, {cx2}, {cy2}]."
            )

        crop_entry = f"/CropBox [ {cx1:.2f} {cy1:.2f} {cx2:.2f} {cy2:.2f} ]".encode("ascii")
        if re.search(rb"/CropBox\s*\[[^\]]*\]", body):
            updated = re.sub(rb"/CropBox\s*\[[^\]]*\]", crop_entry, body)
        else:
            updated = body.rstrip()
            if updated.endswith(b">>"):
                updated = updated[:-2].strip() + b" " + crop_entry + b" >>"
        objs[pid] = (gen, updated)

    out_bytes = serialize_pdf(objs, root_id=cat_id)
    return out_bytes, {
        "toolId": "crop-pdf",
        "pageCount": total,
        "croppedPages": [i + 1 for i in selected],
    }


def pdf_to_jpg(content: bytes, parameters: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    """Render a PDF page (embedded raster image or text layer) to JPEG bytes."""
    validate_pdf_header(content)
    objs = extract_objects(content)
    cat_id = find_catalog_id(objs, content)
    cat_body = objs[cat_id][1]
    pages_m = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", cat_body)
    pages_root_id = int(pages_m.group(1)) if pages_m else cat_id
    page_ids = resolve_page_ids(objs, pages_root_id)
    total = len(page_ids)

    page_num = int(parameters.get("page", 1))
    if page_num < 1 or page_num > total:
        raise ValueError(f"Requested page {page_num} out of range (1-{total}).")
    dpi = max(72, min(300, int(parameters.get("dpi", 150))))
    quality = max(20, min(95, int(parameters.get("quality", 85))))

    pid = page_ids[page_num - 1]
    x1, y1, x2, y2 = _get_page_box(objs[pid][1])
    width_px = max(200, min(2400, int(((x2 - x1) / 72.0) * dpi)))
    height_px = max(200, min(2400, int(((y2 - y1) / 72.0) * dpi)))

    # Render clean page image with extracted text preview (pure-Python without PDFium)
    from app.engines.conversion.pdf_extractor import extract_all_text_from_pdf

    pages_text = extract_all_text_from_pdf(content)
    page_text = pages_text[page_num - 1] if page_num - 1 < len(pages_text) else ""

    img = Image.new("RGB", (width_px, height_px), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    y_cursor = 40
    lines = [ln.strip() for ln in page_text.splitlines() if ln.strip()] or [
        f"Startup-PDF Page {page_num} of {total}"
    ]
    for line in lines[:45]:
        draw.text((40, y_cursor), line[:100], fill=(20, 20, 20))
        y_cursor += 24
        if y_cursor > height_px - 40:
            break

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    jpg_bytes = buf.getvalue()
    return jpg_bytes, {
        "toolId": "pdf-to-jpg",
        "page": page_num,
        "totalPages": total,
        "width": width_px,
        "height": height_px,
        "dpi": dpi,
        "note": "Pure-Python text/layout rasterization (host PDFium not installed).",
    }
