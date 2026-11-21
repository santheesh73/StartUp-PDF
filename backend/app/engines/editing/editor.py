"""Capability-Aware PDF Content Editing Engine (ISO 32000-1 Permissive).

Supports practical PDF content edits while being honest about PDF architecture:
- Text overlays (positioning, multiline, alignment, Standard-14 styles, colors)
- Optional exact-match native stream string replacement when requested & safe
- PNG/JPEG image insertion (aspect-ratio preservation, placement, scaling)
- Shapes & geometric vector overlays (rectangles, lines, arrows, ellipses/circles)
- Annotations (highlight, underline, strikeout, freehand ink paths) written both visually
  and into standard ISO 32000-1 /Annots dictionaries
- Coordinate normalization supporting /Rotate 0, 90, 180, 270 pages
- Non-destructive operation: always writes new output without altering source bytes
"""

import base64
import io
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

from app.engines.conversion.pdf_extractor import (
    decompress_flate_stream,
    escape_pdf_literal,
)
from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.intelligence.validator import PdfValidationService
from app.engines.pdf_utils import (
    PdfStructureError,
    extract_inline_dict,
    extract_int,
    extract_objects,
    extract_rect,
    extract_ref,
    extract_refs_array,
    find_catalog_id,
    hex_to_rgb_floats,
    normalize_visual_box_to_pdf,
    parse_trailer_refs,
    resolve_page_ids,
    serialize_pdf,
    set_dict_entry,
    strip_dict_stream,
    validate_pdf_header,
)


class PdfEditError(ValueError):
    """Raised when an edit operation has invalid coordinates, pages, or inputs."""


@dataclass
class EditResult:
    outputBytes: bytes
    pageCount: int
    appliedOperationsCount: int
    overlayOperationsCount: int
    nativeOperationsCount: int
    annotationsAddedCount: int
    warnings: list[str] = field(default_factory=list)


class PdfEditingEngine:
    """ISO 32000-1 PDF content editing engine implementing overlay and vector edits."""

    SUPPORTED_FONT_VARIANTS = {
        "regular": "Helvetica",
        "bold": "Helvetica-Bold",
        "italic": "Helvetica-Oblique",
        "bold_italic": "Helvetica-BoldOblique",
    }

    @classmethod
    def assess_editability(cls, content: bytes, page_number: int = 1) -> dict[str, Any]:
        """Determine what editing modes are supported on the specified page."""
        insp = PdfDocumentInspectionService.inspect(content)
        if page_number < 1 or page_number > insp.pageCount:
            raise PdfEditError(
                f"Page number {page_number} out of bounds (1..{insp.pageCount})."
            )
        page_info = insp.pages[page_number - 1]
        return {
            "pageNumber": page_number,
            "hasExtractableText": page_info.hasExtractableText,
            "appearsScanned": page_info.appearsScanned,
            "nativeTextReflowSupported": False,
            "nativeExactTextReplaceSupported": (
                page_info.hasExtractableText and not insp.isEncrypted
            ),
            "overlayEditingSupported": not insp.isEncrypted,
            "limitationNote": (
                "PDFs store text as positioned glyph drawing commands rather than reflowable "
                "paragraphs. New text, shapes, images, and annotations are applied cleanly as "
                "capability-aware content overlays and ISO 32000-1 /Annots dictionaries."
            ),
        }

    @classmethod
    def apply_edits(
        cls,
        content: bytes,
        operations: list[dict[str, Any]],
        *,
        image_resolver: Any | None = None,
    ) -> EditResult:
        """Apply an ordered list of edit operations cleanly onto base PDF bytes."""
        validate_pdf_header(content)
        insp = PdfDocumentInspectionService.inspect(content)
        if insp.isEncrypted:
            raise PdfEditError(
                "Cannot edit an encrypted PDF directly. Unlock the document first."
            )
        if not operations:
            raise PdfEditError("No edit operations supplied.")

        objects = extract_objects(content)
        catalog_id = find_catalog_id(objects, content)
        trailer_refs = parse_trailer_refs(content)
        info_id = trailer_refs["info"]
        pages_root_id = extract_ref(objects[catalog_id][1], "Pages")
        if pages_root_id is None:
            raise PdfStructureError("Document Catalog missing /Pages tree.")
        page_ids = resolve_page_ids(objects, pages_root_id)
        pages_root_body = objects[pages_root_id][1]
        root_mbox = extract_rect(pages_root_body, "MediaBox") or [0.0, 0.0, 612.0, 792.0]
        root_rot = extract_int(pages_root_body, "Rotate") or 0

        max_id = max(objects.keys()) if objects else catalog_id

        def alloc_id() -> int:
            nonlocal max_id
            max_id += 1
            return max_id

        # Allocate Standard 14 Helvetica font family objects
        font_refs: dict[str, int] = {}
        font_alias_map = {
            "regular": "F_ED_REG",
            "bold": "F_ED_BLD",
            "italic": "F_ED_ITL",
            "bold_italic": "F_ED_BIT",
        }
        for style, base_font in cls.SUPPORTED_FONT_VARIANTS.items():
            fid = alloc_id()
            font_refs[style] = fid
            objects[fid] = (
                0,
                f"<< /Type /Font /Subtype /Type1 /BaseFont /{base_font} >>".encode("ascii"),
            )

        # Group operations per 0-based page index
        page_streams: dict[int, list[str]] = {i: [] for i in range(len(page_ids))}
        page_images: dict[int, dict[str, int]] = {i: {} for i in range(len(page_ids))}
        page_extgstates: dict[int, dict[str, int]] = {i: {} for i in range(len(page_ids))}
        page_annots: dict[int, list[int]] = {i: [] for i in range(len(page_ids))}
        extg_cache: dict[float, int] = {}

        def get_extg(page_idx: int, opacity: float) -> str:
            clamped = round(max(0.05, min(1.0, opacity)), 2)
            if clamped not in extg_cache:
                gs_id = alloc_id()
                objects[gs_id] = (
                    0,
                    f"<< /Type /ExtGState /ca {clamped:.2f} /CA {clamped:.2f} >>".encode("ascii"),
                )
                extg_cache[clamped] = gs_id
            gs_id = extg_cache[clamped]
            alias = f"GS_{int(clamped * 100)}"
            page_extgstates[page_idx][alias] = gs_id
            return alias

        applied_count = 0
        overlay_count = 0
        native_count = 0
        annots_count = 0
        warnings: list[str] = []

        for op_idx, op in enumerate(operations):
            op_type = str(op.get("type", "")).strip().lower()
            page_num = int(op.get("pageNumber") or op.get("page") or 1)
            if page_num < 1 or page_num > len(page_ids):
                raise PdfEditError(
                    f"Operation {op_idx} specifies invalid page {page_num} "
                    f"(document has {len(page_ids)} pages)."
                )
            p_idx = page_num - 1
            pid = page_ids[p_idx]
            _, pbody = objects[pid]
            mbox = extract_rect(pbody, "MediaBox") or root_mbox
            p_rot = extract_int(pbody, "Rotate")
            rot = ((p_rot if p_rot is not None else root_rot) or 0) % 360
            pw = max(1.0, mbox[2] - mbox[0])
            ph = max(1.0, mbox[3] - mbox[1])
            eff_w = ph if rot in (90, 270) else pw
            eff_h = pw if rot in (90, 270) else ph
            coord_space = str(op.get("coordinateSpace", "visual_top_left"))

            def to_uy(
                vy: float,
                vh: float = 0.0,
                cs: str = coord_space,
                eh: float = eff_h,
            ) -> float:
                if cs == "pdf_bottom_left":
                    return vy
                return eh - vy - vh

            # 1. Exact native stream text replace (when explicitly requested)
            if op_type == "replace_text":
                search_str = str(op.get("searchText", ""))
                repl_str = str(op.get("replaceText", ""))
                if not search_str:
                    raise PdfEditError("replace_text requires non-empty searchText.")
                replaced = cls._native_replace_page_text(pbody, objects, search_str, repl_str)
                if not replaced:
                    warnings.append(
                        f"Page {page_num}: literal text '{search_str}' not directly editable in "
                        "content stream (encoded font or scanned); native replace skipped."
                    )
                else:
                    native_count += 1
                    applied_count += 1
                continue

            # 2. Text overlay
            if op_type in ("add_text", "text"):
                raw_text = str(op.get("text", ""))
                if not raw_text.strip():
                    raise PdfEditError(f"Operation {op_idx} ({op_type}) requires non-empty text.")
                vx = float(op.get("x", 50.0))
                vy = float(op.get("y", 50.0))
                font_size = float(op.get("fontSize", 14.0))
                if font_size <= 0 or font_size > 200:
                    raise PdfEditError(f"Invalid fontSize {font_size} (must be 1..200).")
                cls._validate_coords(vx, vy, eff_w, eff_h)

                bold = bool(op.get("bold", False))
                italic = bool(op.get("italic", False))
                style_key = (
                    "bold_italic"
                    if (bold and italic)
                    else ("bold" if bold else ("italic" if italic else "regular"))
                )
                font_alias = font_alias_map[style_key]
                align = str(op.get("align", "left")).lower()
                box_w = float(op.get("width", 0.0))
                r, g, b = hex_to_rgb_floats(str(op.get("color", "#0F172A")))
                opacity = float(op.get("opacity", 1.0))
                gs_alias = get_extg(p_idx, opacity)

                lines = raw_text.splitlines() or [raw_text]
                line_height = font_size * 1.25
                cmds = [f"q /{gs_alias} gs {r} {g} {b} rg"]
                for line_i, line_str in enumerate(lines):
                    approx_w = len(line_str) * font_size * 0.52
                    draw_x = vx
                    if align == "center":
                        ref_w = box_w if box_w > 0 else 0.0
                        draw_x = vx + (ref_w - approx_w) / 2.0
                    elif align == "right":
                        ref_w = box_w if box_w > 0 else 0.0
                        draw_x = vx + ref_w - approx_w
                    draw_x = max(0.0, min(eff_w - 4.0, draw_x))

                    if coord_space == "pdf_bottom_left":
                        uy = vy - (line_i * line_height)
                    else:
                        uy = eff_h - (vy + font_size + (line_i * line_height))

                    escaped = escape_pdf_literal(line_str)
                    cmds.append(
                        f"BT /{font_alias} {font_size:.2f} Tf "
                        f"1 0 0 1 {draw_x:.2f} {uy:.2f} Tm ({escaped}) Tj ET"
                    )
                cmds.append("Q")
                page_streams[p_idx].append("\n".join(cmds))
                applied_count += 1
                overlay_count += 1
                continue

            # 3. Image insertion
            if op_type in ("add_image", "image"):
                img_bytes = cls._resolve_image_bytes(op, image_resolver=image_resolver)
                img_obj_id, nat_w, nat_h = cls._embed_image_xobject(alloc_id, objects, img_bytes)
                img_alias = f"Im_{img_obj_id}"
                page_images[p_idx][img_alias] = img_obj_id

                vx = float(op.get("x", 50.0))
                vy = float(op.get("y", 50.0))
                req_w = op.get("width")
                req_h = op.get("height")
                preserve_ar = bool(op.get("preserveAspectRatio", True))
                ar = nat_w / max(1, nat_h)

                if req_w is not None and req_h is not None:
                    vw = float(req_w)
                    vh = float(req_h)
                    if preserve_ar:
                        vh = vw / ar
                elif req_w is not None:
                    vw = float(req_w)
                    vh = vw / ar
                elif req_h is not None:
                    vh = float(req_h)
                    vw = vh * ar
                else:
                    vw = min(float(nat_w), eff_w * 0.5)
                    vh = vw / ar

                if vw <= 0 or vh <= 0:
                    raise PdfEditError("Inserted image dimensions must be positive.")
                cls._validate_coords(vx, vy, eff_w, eff_h)

                uy = to_uy(vy, vh)
                opacity = float(op.get("opacity", 1.0))
                gs_alias = get_extg(p_idx, opacity)
                page_streams[p_idx].append(
                    f"q /{gs_alias} gs {vw:.2f} 0 0 {vh:.2f} {vx:.2f} {uy:.2f} cm "
                    f"/{img_alias} Do Q"
                )
                applied_count += 1
                overlay_count += 1
                continue

            # 4. Geometric shapes & freehand drawing
            if op_type in (
                "rectangle", "rect", "ellipse", "circle", "line", "arrow", "freehand", "ink"
            ):
                r_s, g_s, b_s = hex_to_rgb_floats(str(op.get("strokeColor", "#1D4ED8")))
                fill_hex = op.get("fillColor")
                stroke_w = max(0.5, min(32.0, float(op.get("strokeWidth", 2.0))))
                opacity = float(op.get("opacity", 1.0))
                gs_alias = get_extg(p_idx, opacity)

                if op_type in ("rectangle", "rect"):
                    vx = float(op.get("x", 50.0))
                    vy = float(op.get("y", 50.0))
                    vw = float(op.get("width", 120.0))
                    vh = float(op.get("height", 80.0))
                    cls._validate_coords(vx, vy, eff_w, eff_h)
                    uy = to_uy(vy, vh)
                    paint_op = "S"
                    fill_cmd = ""
                    if fill_hex:
                        r_f, g_f, b_f = hex_to_rgb_floats(str(fill_hex))
                        fill_cmd = f"{r_f} {g_f} {b_f} rg "
                        paint_op = "B"
                    page_streams[p_idx].append(
                        f"q /{gs_alias} gs {stroke_w:.2f} w {r_s} {g_s} {b_s} RG {fill_cmd}"
                        f"{vx:.2f} {uy:.2f} {vw:.2f} {vh:.2f} re {paint_op} Q"
                    )
                    if op.get("asAnnotation", False):
                        rect = cls._visual_box_to_annot_rect(vx, vy, vw, vh, mbox, rot, coord_space)
                        aid = alloc_id()
                        objects[aid] = (
                            0,
                            cls._build_annot_dict("Square", rect, (r_s, g_s, b_s)),
                        )
                        page_annots[p_idx].append(aid)
                        annots_count += 1

                elif op_type in ("ellipse", "circle"):
                    vx = float(op.get("x", 50.0))
                    vy = float(op.get("y", 50.0))
                    vw = float(op.get("width", 100.0))
                    vh = (
                        vw
                        if op_type == "circle" and "height" not in op
                        else float(op.get("height", 100.0))
                    )
                    cls._validate_coords(vx, vy, eff_w, eff_h)
                    uy = to_uy(vy, vh)
                    cx = vx + vw / 2.0
                    cy = uy + vh / 2.0
                    rx = vw / 2.0
                    ry = vh / 2.0
                    k = 0.55228475
                    paint_op = "S"
                    fill_cmd = ""
                    if fill_hex:
                        r_f, g_f, b_f = hex_to_rgb_floats(str(fill_hex))
                        fill_cmd = f"{r_f} {g_f} {b_f} rg "
                        paint_op = "B"
                    path = (
                        f"{cx + rx:.2f} {cy:.2f} m "
                        f"{cx + rx:.2f} {cy + k * ry:.2f} "
                        f"{cx + k * rx:.2f} {cy + ry:.2f} {cx:.2f} {cy + ry:.2f} c "
                        f"{cx - k * rx:.2f} {cy + ry:.2f} "
                        f"{cx - rx:.2f} {cy + k * ry:.2f} {cx - rx:.2f} {cy:.2f} c "
                        f"{cx - rx:.2f} {cy - k * ry:.2f} "
                        f"{cx - k * rx:.2f} {cy - ry:.2f} {cx:.2f} {cy - ry:.2f} c "
                        f"{cx + k * rx:.2f} {cy - ry:.2f} "
                        f"{cx + rx:.2f} {cy - k * ry:.2f} {cx + rx:.2f} {cy:.2f} c"
                    )
                    page_streams[p_idx].append(
                        f"q /{gs_alias} gs {stroke_w:.2f} w {r_s} {g_s} {b_s} RG "
                        f"{fill_cmd}{path} {paint_op} Q"
                    )
                    if op.get("asAnnotation", False):
                        rect = cls._visual_box_to_annot_rect(vx, vy, vw, vh, mbox, rot, coord_space)
                        aid = alloc_id()
                        objects[aid] = (
                            0,
                            cls._build_annot_dict("Circle", rect, (r_s, g_s, b_s)),
                        )
                        page_annots[p_idx].append(aid)
                        annots_count += 1

                elif op_type in ("line", "arrow"):
                    x1 = float(op.get("x1", op.get("x", 50.0)))
                    y1 = float(op.get("y1", op.get("y", 50.0)))
                    x2 = float(op.get("x2", x1 + 120.0))
                    y2 = float(op.get("y2", y1 + 40.0))
                    cls._validate_coords(x1, y1, eff_w, eff_h)
                    cls._validate_coords(x2, y2, eff_w, eff_h)
                    uy1 = eff_h - y1 if coord_space != "pdf_bottom_left" else y1
                    uy2 = eff_h - y2 if coord_space != "pdf_bottom_left" else y2

                    segs = [f"{x1:.2f} {uy1:.2f} m {x2:.2f} {uy2:.2f} l S"]
                    if op_type == "arrow":
                        ang = math.atan2(uy2 - uy1, x2 - x1)
                        head_len = max(8.0, stroke_w * 4.0)
                        a1 = ang + math.pi * 0.82
                        a2 = ang - math.pi * 0.82
                        ax1, ay1 = x2 + head_len * math.cos(a1), uy2 + head_len * math.sin(a1)
                        ax2, ay2 = x2 + head_len * math.cos(a2), uy2 + head_len * math.sin(a2)
                        segs.append(
                            f"{ax1:.2f} {ay1:.2f} m {x2:.2f} {uy2:.2f} l {ax2:.2f} {ay2:.2f} l S"
                        )
                    page_streams[p_idx].append(
                        f"q /{gs_alias} gs 1 J 1 j {stroke_w:.2f} w {r_s} {g_s} {b_s} RG "
                        + " ".join(segs)
                        + " Q"
                    )

                elif op_type in ("freehand", "ink"):
                    raw_pts = op.get("points", [])
                    if not isinstance(raw_pts, list) or len(raw_pts) < 2:
                        raise PdfEditError("Freehand stroke requires at least 2 [x, y] points.")
                    u_pts: list[tuple[float, float]] = []
                    for pt in raw_pts:
                        px_v, py_v = float(pt[0]), float(pt[1])
                        cls._validate_coords(px_v, py_v, eff_w, eff_h)
                        uy_v = eff_h - py_v if coord_space != "pdf_bottom_left" else py_v
                        u_pts.append((px_v, uy_v))

                    path_cmds = [f"{u_pts[0][0]:.2f} {u_pts[0][1]:.2f} m"]
                    for ux_pt, uy_pt in u_pts[1:]:
                        path_cmds.append(f"{ux_pt:.2f} {uy_pt:.2f} l")
                    page_streams[p_idx].append(
                        f"q /{gs_alias} gs 1 J 1 j {stroke_w:.2f} w {r_s} {g_s} {b_s} RG "
                        + " ".join(path_cmds)
                        + " S Q"
                    )
                    # Add genuine /Ink annotation object
                    xs = [p[0] for p in raw_pts]
                    ys = [p[1] for p in raw_pts]
                    min_x, max_x = min(xs), max(xs)
                    min_y, max_y = min(ys), max(ys)
                    rect = cls._visual_box_to_annot_rect(
                        min_x,
                        min_y,
                        max(4.0, max_x - min_x),
                        max(4.0, max_y - min_y),
                        mbox,
                        rot,
                        coord_space,
                    )
                    aid = alloc_id()
                    ink_coords = " ".join(f"{ux:.2f} {uy:.2f}" for ux, uy in u_pts)
                    objects[aid] = (
                        0,
                        f"<< /Type /Annot /Subtype /Ink /Rect [ {rect[0]:.2f} {rect[1]:.2f} "
                        f"{rect[2]:.2f} {rect[3]:.2f} ] /C [ {r_s} {g_s} {b_s} ] "
                        f"/InkList [ [ {ink_coords} ] ] /F 4 >>".encode("ascii"),
                    )
                    page_annots[p_idx].append(aid)
                    annots_count += 1

                applied_count += 1
                overlay_count += 1
                continue

            # 5. Text Markup Annotations (Highlight, Underline, Strikeout)
            if op_type in ("highlight", "underline", "strikeout"):
                vx = float(op.get("x", 50.0))
                vy = float(op.get("y", 50.0))
                vw = float(op.get("width", 140.0))
                vh = float(op.get("height", 18.0))
                cls._validate_coords(vx, vy, eff_w, eff_h)
                if vw <= 0 or vh <= 0:
                    raise PdfEditError("Markup annotation width and height must be positive.")
                uy = to_uy(vy, vh)

                default_hex = "#FACC15" if op_type == "highlight" else "#EF4444"
                r_m, g_m, b_m = hex_to_rgb_floats(str(op.get("color", default_hex)))
                opacity = float(op.get("opacity", 0.35 if op_type == "highlight" else 1.0))
                gs_alias = get_extg(p_idx, opacity)

                if op_type == "highlight":
                    subtype = "Highlight"
                    page_streams[p_idx].append(
                        f"q /{gs_alias} gs {r_m} {g_m} {b_m} rg "
                        f"{vx:.2f} {uy:.2f} {vw:.2f} {vh:.2f} re f Q"
                    )
                elif op_type == "underline":
                    subtype = "Underline"
                    page_streams[p_idx].append(
                        f"q /{gs_alias} gs 1.5 w {r_m} {g_m} {b_m} RG "
                        f"{vx:.2f} {uy:.2f} m {vx + vw:.2f} {uy:.2f} l S Q"
                    )
                else:
                    subtype = "StrikeOut"
                    mid_y = uy + vh * 0.5
                    page_streams[p_idx].append(
                        f"q /{gs_alias} gs 1.5 w {r_m} {g_m} {b_m} RG "
                        f"{vx:.2f} {mid_y:.2f} m {vx + vw:.2f} {mid_y:.2f} l S Q"
                    )

                rect = cls._visual_box_to_annot_rect(vx, vy, vw, vh, mbox, rot, coord_space)
                aid = alloc_id()
                objects[aid] = (
                    0,
                    cls._build_annot_dict(subtype, rect, (r_m, g_m, b_m), include_quads=True),
                )
                page_annots[p_idx].append(aid)
                annots_count += 1
                applied_count += 1
                overlay_count += 1
                continue

            raise PdfEditError(f"Unsupported edit operation type: '{op_type}'.")

        # Write accumulated streams, resources, and annotations onto each modified page
        for p_idx, cmds in page_streams.items():
            if not cmds and not page_annots[p_idx]:
                continue
            pid = page_ids[p_idx]
            p_gen, pbody = objects[pid]
            mbox = extract_rect(pbody, "MediaBox") or root_mbox
            p_rot = extract_int(pbody, "Rotate")
            rot = ((p_rot if p_rot is not None else root_rot) or 0) % 360

            if cmds:
                x0, y0, x1, y1 = mbox
                if rot == 90:
                    ctm = f"0 1 -1 0 {x1:.4f} {y0:.4f} cm"
                elif rot == 180:
                    ctm = f"-1 0 0 -1 {x1:.4f} {y1:.4f} cm"
                elif rot == 270:
                    ctm = f"0 -1 1 0 {x0:.4f} {y1:.4f} cm"
                else:
                    ctm = f"1 0 0 1 {x0:.4f} {y0:.4f} cm"

                full_stream = ("q\n" + ctm + "\n" + "\n".join(cmds) + "\nQ\n").encode(
                    "latin-1", errors="replace"
                )
                stream_id = alloc_id()
                objects[stream_id] = (
                    0,
                    f"<< /Length {len(full_stream)} >>\nstream\n".encode("ascii")
                    + full_stream
                    + b"\nendstream",
                )

                # Attach stream without touching original content stream
                single_c = extract_ref(pbody, "Contents")
                array_c = extract_refs_array(pbody, "Contents")
                if single_c is not None:
                    pbody = set_dict_entry(
                        pbody, "Contents", f"[ {single_c} 0 R {stream_id} 0 R ]".encode("ascii")
                    )
                elif array_c:
                    refs_s = " ".join(f"{cid} 0 R" for cid in [*array_c, stream_id])
                    pbody = set_dict_entry(pbody, "Contents", f"[ {refs_s} ]".encode("ascii"))
                else:
                    pbody = set_dict_entry(pbody, "Contents", f"{stream_id} 0 R".encode("ascii"))

                # Merge Fonts, ExtGState, and XObjects cleanly into /Resources
                pbody = cls._merge_page_resources(
                    pid,
                    pbody,
                    objects,
                    fonts={font_alias_map[k]: font_refs[k] for k in cls.SUPPORTED_FONT_VARIANTS},
                    xobjects=page_images[p_idx],
                    extgstates=page_extgstates[p_idx],
                )

            if page_annots[p_idx]:
                existing_annots = extract_refs_array(pbody, "Annots")
                merged_annots = existing_annots + page_annots[p_idx]
                annots_str = " ".join(f"{aid} 0 R" for aid in merged_annots)
                pbody = set_dict_entry(pbody, "Annots", f"[ {annots_str} ]".encode("ascii"))

            objects[pid] = (p_gen, pbody)

        output_bytes = serialize_pdf(objects, catalog_id=catalog_id, info_id=info_id)

        # Post-edit validation: ensure reopened PDF has identical page count and valid structure
        val = PdfValidationService.validate(
            output_bytes,
            expected_min_pages=insp.pageCount,
            expected_min_annotations=insp.annotationCount + annots_count,
        )
        if not val.isValid:
            raise PdfStructureError(
                f"Edited PDF failed post-save validation: {'; '.join(val.errors)}"
            )

        return EditResult(
            outputBytes=output_bytes,
            pageCount=insp.pageCount,
            appliedOperationsCount=applied_count,
            overlayOperationsCount=overlay_count,
            nativeOperationsCount=native_count,
            annotationsAddedCount=annots_count,
            warnings=warnings,
        )

    @staticmethod
    def _validate_coords(x: float, y: float, page_w: float, page_h: float) -> None:
        if x < -10.0 or y < -10.0 or x > page_w + 50.0 or y > page_h + 50.0:
            raise PdfEditError(
                f"Edit coordinate ({x}, {y}) is outside page bounds ({page_w}x{page_h})."
            )

    @staticmethod
    def _visual_box_to_annot_rect(
        vx: float,
        vy: float,
        vw: float,
        vh: float,
        mbox: list[float],
        rot: int,
        coord_space: str,
    ) -> list[float]:
        llx, lly, pw, ph = normalize_visual_box_to_pdf(
            vx, vy, vw, vh, mbox, rot, coordinate_space=coord_space
        )
        return [llx, lly, llx + pw, lly + ph]

    @staticmethod
    def _build_annot_dict(
        subtype: str,
        rect: list[float],
        color: tuple[float, float, float],
        *,
        include_quads: bool = False,
    ) -> bytes:
        r, g, b = color
        x1, y1, x2, y2 = rect
        quads = ""
        if include_quads:
            quads = (
                f" /QuadPoints [ {x1:.2f} {y2:.2f} {x2:.2f} {y2:.2f} "
                f"{x1:.2f} {y1:.2f} {x2:.2f} {y1:.2f} ]"
            )
        return (
            f"<< /Type /Annot /Subtype /{subtype} "
            f"/Rect [ {x1:.2f} {y1:.2f} {x2:.2f} {y2:.2f} ] "
            f"/C [ {r} {g} {b} ]{quads} /F 4 >>"
        ).encode("ascii")

    @staticmethod
    def _resolve_image_bytes(op: dict[str, Any], image_resolver: Any | None = None) -> bytes:
        if "imageBytes" in op and isinstance(op["imageBytes"], (bytes, bytearray)):
            return bytes(op["imageBytes"])
        if "imageBase64" in op and op["imageBase64"]:
            b64_data = str(op["imageBase64"])
            if "," in b64_data:
                b64_data = b64_data.split(",", 1)[1]
            return base64.b64decode(b64_data)
        if "imageFileId" in op and op["imageFileId"] and image_resolver is not None:
            resolved = image_resolver(str(op["imageFileId"]))
            if resolved:
                return bytes(resolved)
        if "imagePath" in op and op["imagePath"]:
            path = Path(str(op["imagePath"]))
            if path.is_file():
                return path.read_bytes()
        raise PdfEditError("Image operation requires valid imageBase64, imageFileId, or imagePath.")

    @staticmethod
    def _embed_image_xobject(
        alloc_id: Any,
        objects: dict[int, tuple[int, bytes]],
        raw_bytes: bytes,
    ) -> tuple[int, int, int]:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                fmt = (img.format or "").upper()
                width, height = img.size
                if width <= 0 or height <= 0:
                    raise PdfEditError("Image dimensions must be strictly positive.")

                # Use direct DCT passthrough if JPEG RGB/Grayscale
                if fmt == "JPEG" and img.mode in ("RGB", "L"):
                    cs = "/DeviceGray" if img.mode == "L" else "/DeviceRGB"
                    img_id = alloc_id()
                    header = (
                        f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} "
                        f"/ColorSpace {cs} /BitsPerComponent 8 /Filter /DCTDecode "
                        f"/Length {len(raw_bytes)} >>\nstream\n"
                    ).encode("ascii")
                    objects[img_id] = (0, header + raw_bytes + b"\nendstream")
                    return img_id, width, height

                # Convert PNG / RGBA / other PIL formats safely to RGB JPEG buffer
                rgb_img = img.convert("RGB")
                buf = io.BytesIO()
                rgb_img.save(buf, format="JPEG", quality=90)
                jpeg_bytes = buf.getvalue()
                img_id = alloc_id()
                header = (
                    f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} "
                    f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
                    f"/Length {len(jpeg_bytes)} >>\nstream\n"
                ).encode("ascii")
                objects[img_id] = (0, header + jpeg_bytes + b"\nendstream")
                return img_id, width, height
        except PdfEditError:
            raise
        except Exception as err:
            raise PdfEditError(f"Failed to decode PNG/JPEG image for embedding: {err}") from err

    @staticmethod
    def _native_replace_page_text(
        page_body: bytes,
        objects: dict[int, tuple[int, bytes]],
        search_text: str,
        replace_text: str,
    ) -> bool:
        """Exact-match literal text replacement in uncompressed/Flate content streams."""
        c_refs: list[int] = []
        single = extract_ref(page_body, "Contents")
        if single is not None:
            c_refs.append(single)
        else:
            c_refs.extend(extract_refs_array(page_body, "Contents"))

        search_bytes = escape_pdf_literal(search_text).encode("latin-1", errors="replace")
        replace_bytes = escape_pdf_literal(replace_text).encode("latin-1", errors="replace")

        changed = False
        for cid in c_refs:
            if cid not in objects:
                continue
            gen, body = objects[cid]
            dict_part, raw_stream = strip_dict_stream(body)
            if raw_stream is None:
                continue
            is_flate = b"/FlateDecode" in dict_part
            decoded = decompress_flate_stream(raw_stream) if is_flate else raw_stream
            target = b"(" + search_bytes + b")"
            if target in decoded:
                updated_stream = decoded.replace(target, b"(" + replace_bytes + b")")
                new_dict = re.sub(rb"/Filter\s*/FlateDecode", b"", dict_part)
                new_dict = set_dict_entry(
                    new_dict, "Length", str(len(updated_stream)).encode("ascii")
                )
                objects[cid] = (
                    gen,
                    new_dict + b"\nstream\n" + updated_stream + b"\nendstream",
                )
                changed = True
        return changed

    @staticmethod
    def _merge_page_resources(
        page_id: int,
        page_body: bytes,
        objects: dict[int, tuple[int, bytes]],
        *,
        fonts: dict[str, int],
        xobjects: dict[str, int],
        extgstates: dict[str, int],
    ) -> bytes:
        res_ref = extract_ref(page_body, "Resources")
        if res_ref and res_ref in objects:
            r_gen, res_dict = objects[res_ref]
        else:
            res_dict = extract_inline_dict(page_body, "Resources") or b"<< >>"
            r_gen = 0

        def inject_subdict(parent: bytes, sub_key: str, entries: dict[str, int]) -> bytes:
            if not entries:
                return parent
            entry_str = " ".join(f"/{k} {v} 0 R" for k, v in entries.items())
            sub_ref = extract_ref(parent, sub_key)
            if sub_ref and sub_ref in objects:
                s_gen, s_body = objects[sub_ref]
                close_pos = s_body.rfind(b">>")
                if close_pos != -1:
                    objects[sub_ref] = (
                        s_gen,
                        s_body[:close_pos] + b" " + entry_str.encode("ascii") + b" >>",
                    )
                return parent

            inline_pat = re.compile(rf"/{sub_key}\s*<<".encode("ascii"))
            if inline_pat.search(parent):
                return inline_pat.sub(
                    f"/{sub_key} << {entry_str} ".encode("ascii"), parent, count=1
                )
            return set_dict_entry(parent, sub_key, f"<< {entry_str} >>".encode("ascii"))

        updated_res = inject_subdict(res_dict, "Font", fonts)
        updated_res = inject_subdict(updated_res, "XObject", xobjects)
        updated_res = inject_subdict(updated_res, "ExtGState", extgstates)

        if res_ref and res_ref in objects:
            objects[res_ref] = (r_gen, updated_res)
            return page_body
        return set_dict_entry(page_body, "Resources", updated_res)
