"""Shared Pure-Python ISO 32000-1 PDF Object & Coordinate Utilities.

Provides low-level dictionary parsing, string decoding/encoding (including UTF-16BE BOM),
coordinate normalization across rotated MediaBoxes, and deterministic serialization.
Strictly uses Python standard library to preserve 100% permissive licensing.
"""

import re


class PdfStructureError(ValueError):
    """Raised when a PDF structure fails ISO 32000-1 syntax verification."""


def validate_pdf_header(content: bytes) -> str:
    """Validate %PDF- magic header within the first 1024 bytes."""
    if not content or len(content) < 16:
        raise PdfStructureError("PDF payload is empty or too short.")
    header_idx = content.find(b"%PDF-")
    if header_idx == -1 or header_idx > 1024:
        raise PdfStructureError("Missing or misplaced %PDF- header magic bytes.")
    end_header = content.find(b"\n", header_idx)
    if end_header == -1:
        end_header = min(len(content), header_idx + 16)
    return content[header_idx:end_header].decode("latin-1", errors="replace").strip()


def extract_objects(content: bytes) -> dict[int, tuple[int, bytes]]:
    """Extract indirect objects mapping obj_id -> (generation, body_bytes)."""
    pattern = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)endobj", re.DOTALL)
    objects: dict[int, tuple[int, bytes]] = {}
    for match in pattern.finditer(content):
        obj_id = int(match.group(1))
        gen = int(match.group(2))
        body = match.group(3).strip()
        # Keep the latest incremental update definition for duplicate obj_ids
        objects[obj_id] = (gen, body)
    if not objects:
        raise PdfStructureError("No indirect PDF objects found in document.")
    return objects


def parse_trailer_refs(content: bytes) -> dict[str, int | None]:
    """Extract /Root, /Info, and /Encrypt indirect object IDs from trailer/xref stream."""
    root_id: int | None = None
    info_id: int | None = None
    encrypt_id: int | None = None

    trailer_idx = content.rfind(b"trailer")
    chunk = content[trailer_idx:] if trailer_idx != -1 else content[-4096:]

    root_m = re.search(rb"/Root\s+(\d+)\s+\d+\s+R", chunk)
    if root_m:
        root_id = int(root_m.group(1))

    info_m = re.search(rb"/Info\s+(\d+)\s+\d+\s+R", chunk)
    if info_m:
        info_id = int(info_m.group(1))

    enc_m = re.search(rb"/Encrypt\s+(\d+)\s+\d+\s+R", chunk)
    if enc_m:
        encrypt_id = int(enc_m.group(1))

    return {"root": root_id, "info": info_id, "encrypt": encrypt_id}


def find_catalog_id(objects: dict[int, tuple[int, bytes]], content: bytes) -> int:
    """Locate the Document Catalog object ID."""
    refs = parse_trailer_refs(content)
    if refs["root"] and refs["root"] in objects:
        return refs["root"]
    for obj_id, (_, body) in objects.items():
        if b"/Type" in body and b"/Catalog" in body and b"/Pages" in body:
            return obj_id
    for obj_id, (_, body) in objects.items():
        if b"/Catalog" in body:
            return obj_id
    raise PdfStructureError("Could not locate PDF Document Catalog (/Root).")


def resolve_page_ids(
    objects: dict[int, tuple[int, bytes]],
    pages_node_id: int,
    visited: set[int] | None = None,
) -> list[int]:
    """Recursively resolve all /Page indirect object IDs in document order."""
    if visited is None:
        visited = set()
    if pages_node_id in visited or pages_node_id not in objects:
        return []
    visited.add(pages_node_id)

    _, body = objects[pages_node_id]
    if re.search(rb"/Type\s*/Page\b", body) and not re.search(rb"/Type\s*/Pages\b", body):
        return [pages_node_id]

    kids_match = re.search(rb"/Kids\s*\[(.*?)\]", body, re.DOTALL)
    if not kids_match:
        return []

    page_ids: list[int] = []
    for ref in re.finditer(rb"(\d+)\s+(\d+)\s+R", kids_match.group(1)):
        child_id = int(ref.group(1))
        if child_id in objects:
            child_body = objects[child_id][1]
            if re.search(rb"/Type\s*/Pages\b", child_body) or b"/Kids" in child_body:
                page_ids.extend(resolve_page_ids(objects, child_id, visited))
            else:
                page_ids.append(child_id)
    return page_ids


def extract_ref(body: bytes, key: str) -> int | None:
    """Extract indirect reference ID for `/{key} X Y R`."""
    pattern = re.compile(rf"/{re.escape(key)}\b\s+(\d+)\s+\d+\s+R".encode("ascii"))
    m = pattern.search(body)
    return int(m.group(1)) if m else None


def extract_refs_array(body: bytes, key: str) -> list[int]:
    """Extract list of indirect IDs from `/{key} [ 1 0 R 2 0 R ]`."""
    pattern = re.compile(rf"/{re.escape(key)}\b\s*\[(.*?)\]".encode("ascii"), re.DOTALL)
    m = pattern.search(body)
    if not m:
        return []
    return [int(r.group(1)) for r in re.finditer(rb"(\d+)\s+\d+\s+R", m.group(1))]


def extract_name(body: bytes, key: str) -> str | None:
    """Extract a PDF name value `/{key} /Value`."""
    pattern = re.compile(rf"/{re.escape(key)}\b\s*/([A-Za-z0-9_.+-]+)".encode("ascii"))
    m = pattern.search(body)
    return m.group(1).decode("ascii", errors="replace") if m else None


def extract_int(body: bytes, key: str) -> int | None:
    """Extract an integer value `/{key} 123`."""
    pattern = re.compile(rf"/{re.escape(key)}\b\s+(-?\d+)".encode("ascii"))
    m = pattern.search(body)
    return int(m.group(1)) if m else None


def extract_rect(body: bytes, key: str) -> list[float] | None:
    """Extract 4-number rectangle `/{key} [ x1 y1 x2 y2 ]`."""
    pattern = re.compile(
        rf"/{re.escape(key)}\b\s*\[\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)"
        rf"\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\]".encode("ascii")
    )
    m = pattern.search(body)
    if not m:
        return None
    return [float(m.group(i)) for i in range(1, 5)]


def decode_pdf_literal(raw_bytes: bytes) -> str:
    """Decode literal string content (inside outer parentheses) with PDF escapes."""
    out: list[str] = []
    i = 0
    n = len(raw_bytes)
    while i < n:
        ch = raw_bytes[i]
        if ch == 92 and i + 1 < n:  # backslash '\'
            nxt = raw_bytes[i + 1]
            if nxt == ord("n"):
                out.append("\n")
                i += 2
            elif nxt == ord("r"):
                out.append("\r")
                i += 2
            elif nxt == ord("t"):
                out.append("\t")
                i += 2
            elif nxt == ord("b"):
                out.append("\b")
                i += 2
            elif nxt == ord("f"):
                out.append("\f")
                i += 2
            elif nxt in (ord("("), ord(")"), ord("\\")):
                out.append(chr(nxt))
                i += 2
            elif ord("0") <= nxt <= ord("7"):
                oct_digits = bytes([nxt])
                j = i + 2
                while j < n and len(oct_digits) < 3 and ord("0") <= raw_bytes[j] <= ord("7"):
                    oct_digits += bytes([raw_bytes[j]])
                    j += 1
                out.append(chr(int(oct_digits, 8)))
                i = j
            else:
                out.append(chr(nxt))
                i += 2
        else:
            out.append(chr(ch))
            i += 1
    return "".join(out)


def decode_pdf_hex_string(hex_bytes: bytes) -> str:
    """Decode hex string payload (ASCII hex chars) including UTF-16BE BOM."""
    cleaned = re.sub(rb"\s+", b"", hex_bytes).decode("ascii", errors="ignore")
    if len(cleaned) % 2 != 0:
        cleaned += "0"
    raw = bytes.fromhex(cleaned)
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="replace")
    return raw.decode("latin-1", errors="replace")


def extract_pdf_string(body: bytes, key: str) -> str | None:
    """Extract literal (...) or hex <...> string for `/{key}`."""
    key_pattern = re.compile(rf"/{re.escape(key)}\b\s*".encode("ascii"))
    m = key_pattern.search(body)
    if not m:
        return None
    pos = m.end()
    if pos >= len(body):
        return None

    # Literal string (...) handling balanced nested parentheses & escapes
    if body[pos] == ord("("):
        depth = 0
        start = pos + 1
        i = pos
        while i < len(body):
            b = body[i]
            if b == 92:  # backslash escape
                i += 2
                continue
            if b == ord("("):
                depth += 1
            elif b == ord(")"):
                depth -= 1
                if depth == 0:
                    raw = body[start:i]
                    if raw.startswith(b"\xfe\xff"):
                        return raw[2:].decode("utf-16-be", errors="replace")
                    return decode_pdf_literal(raw)
            i += 1
        return None

    # Hex string <...> (not dictionary <<)
    if body[pos] == ord("<") and (pos + 1 >= len(body) or body[pos + 1] != ord("<")):
        end_hex = body.find(b">", pos + 1)
        if end_hex != -1:
            return decode_pdf_hex_string(body[pos + 1 : end_hex])

    return None


def encode_pdf_string(text: str) -> bytes:
    """Encode string safely as PDF literal (ASCII/Latin-1) or UTF-16BE hex string."""
    try:
        raw = text.encode("latin-1")
        # Escape backslash and parentheses
        escaped = (
            raw.replace(b"\\", b"\\\\")
            .replace(b"(", b"\\(")
            .replace(b")", b"\\)")
            .replace(b"\r", b"\\r")
            .replace(b"\n", b"\\n")
        )
        return b"(" + escaped + b")"
    except UnicodeEncodeError:
        utf16 = b"\xfe\xff" + text.encode("utf-16-be")
        return b"<" + utf16.hex().upper().encode("ascii") + b">"


def strip_dict_stream(body: bytes) -> tuple[bytes, bytes | None]:
    """Separate object dictionary bytes from optional `stream...endstream` bytes."""
    stream_idx = body.find(b"stream")
    if stream_idx == -1:
        return body, None
    dict_part = body[:stream_idx].strip()
    endstream_idx = body.rfind(b"endstream")
    if endstream_idx == -1:
        return dict_part, None
    start = stream_idx + len(b"stream")
    if start < len(body) and body[start : start + 2] == b"\r\n":
        start += 2
    elif start < len(body) and body[start : start + 1] in (b"\r", b"\n"):
        start += 1
    raw_stream = body[start:endstream_idx]
    if raw_stream.endswith(b"\r\n"):
        raw_stream = raw_stream[:-2]
    elif raw_stream.endswith(b"\n") or raw_stream.endswith(b"\r"):
        raw_stream = raw_stream[:-1]
    return dict_part, raw_stream


def _scan_balanced_span(data: bytes, start: int, open_seq: bytes, close_seq: bytes) -> int | None:
    """Return end index (past close_seq) of a balanced delimiter block, or None."""
    if not data.startswith(open_seq, start):
        return None
    depth = 0
    i = start
    n = len(data)
    ol = len(open_seq)
    cl = len(close_seq)
    while i < n:
        if data[i] == ord("("):
            # Skip literal strings so nested parens don't confuse brackets
            j = i + 1
            p_depth = 1
            while j < n and p_depth > 0:
                if data[j] == 92:
                    j += 2
                    continue
                if data[j] == ord("("):
                    p_depth += 1
                elif data[j] == ord(")"):
                    p_depth -= 1
                j += 1
            i = j
            continue
        if data.startswith(open_seq, i):
            depth += 1
            i += ol
        elif data.startswith(close_seq, i):
            depth -= 1
            i += cl
            if depth == 0:
                return i
        else:
            i += 1
    return None


def extract_inline_dict(body: bytes, key: str) -> bytes | None:
    """Extract balanced `<< ... >>` inline dictionary value for `/{key}`."""
    pat = re.compile(rf"/{re.escape(key)}\b\s*<<".encode("ascii"))
    m = pat.search(body)
    if not m:
        return None
    start_dict = m.end() - 2
    end_dict = _scan_balanced_span(body, start_dict, b"<<", b">>")
    if end_dict is None:
        return None
    return body[start_dict:end_dict]


def extract_balanced_array(body: bytes, key: str) -> bytes | None:
    """Extract balanced `[ ... ]` array bytes for `/{key}`."""
    pat = re.compile(rf"/{re.escape(key)}\b\s*\[".encode("ascii"))
    m = pat.search(body)
    if not m:
        return None
    start_arr = m.end() - 1
    end_arr = _scan_balanced_span(body, start_arr, b"[", b"]")
    if end_arr is None:
        return None
    return body[start_arr:end_arr]


def _remove_dict_key(dict_bytes: bytes, key: str) -> bytes:
    """Safely remove top-level `/{key} <value>` including inline dicts/arrays/strings."""
    pat = re.compile(rf"/{re.escape(key)}\b\s*".encode("ascii"))
    pos = 0
    # Scan for key only at top level (depth == 1 inside outer << >>)
    i = dict_bytes.find(b"<<")
    if i == -1:
        return dict_bytes
    depth = 0
    n = len(dict_bytes)
    while i < n:
        if dict_bytes[i] == ord("("):
            j = i + 1
            pd = 1
            while j < n and pd > 0:
                if dict_bytes[j] == 92:
                    j += 2
                    continue
                if dict_bytes[j] == ord("("):
                    pd += 1
                elif dict_bytes[j] == ord(")"):
                    pd -= 1
                j += 1
            i = j
            continue
        if dict_bytes.startswith(b"<<", i):
            depth += 1
            i += 2
            continue
        if dict_bytes.startswith(b">>", i):
            depth -= 1
            i += 2
            if depth <= 0:
                break
            continue
        if depth == 1 and dict_bytes[i] == ord("/"):
            m = pat.match(dict_bytes, i)
            if m:
                val_start = m.end()
                val_end = val_start
                if val_start < n:
                    if dict_bytes.startswith(b"<<", val_start):
                        val_end = (
                            _scan_balanced_span(dict_bytes, val_start, b"<<", b">>")
                            or val_start
                        )
                    elif dict_bytes[val_start] == ord("["):
                        val_end = (
                            _scan_balanced_span(dict_bytes, val_start, b"[", b"]")
                            or val_start
                        )
                    elif dict_bytes[val_start] == ord("("):
                        j = val_start + 1
                        pd = 1
                        while j < n and pd > 0:
                            if dict_bytes[j] == 92:
                                j += 2
                                continue
                            if dict_bytes[j] == ord("("):
                                pd += 1
                            elif dict_bytes[j] == ord(")"):
                                pd -= 1
                            j += 1
                        val_end = j
                    elif dict_bytes[val_start] == ord("<"):
                        end_h = dict_bytes.find(b">", val_start + 1)
                        val_end = end_h + 1 if end_h != -1 else val_start
                    elif dict_bytes[val_start] == ord("/"):
                        nm = re.match(rb"/[A-Za-z0-9_.+-]+", dict_bytes[val_start:])
                        val_end = val_start + nm.end() if nm else val_start
                    else:
                        tok_m = re.match(
                            rb"(?:\d+\s+\d+\s+R|-?\d+(?:\.\d+)?|true|false|null)",
                            dict_bytes[val_start:],
                        )
                        val_end = val_start + tok_m.end() if tok_m else val_start
                if val_end > val_start:
                    return dict_bytes[:i] + dict_bytes[val_end:]
        i += 1
    _ = pos
    return dict_bytes


def set_dict_entry(dict_bytes: bytes, key: str, value_bytes: bytes) -> bytes:
    """Set or insert `/{key} value` cleanly into a top-level PDF dictionary."""
    cleaned = _remove_dict_key(dict_bytes, key)
    entry = f"/{key} ".encode("ascii") + value_bytes

    close_idx = cleaned.rfind(b">>")
    if close_idx == -1:
        return b"<< " + entry + b" >>"
    before = cleaned[:close_idx].rstrip()
    return before + b" " + entry + b" >>" + cleaned[close_idx + 2 :]


def remove_dict_entry(dict_bytes: bytes, key: str) -> bytes:
    """Remove top-level `/{key}` entry from a PDF dictionary."""
    return _remove_dict_key(dict_bytes, key)


def hex_to_rgb_floats(hex_color: str) -> tuple[float, float, float]:
    """Convert `#RRGGBB` string into 0.0-1.0 RGB float tuple."""
    clean = hex_color.strip().lstrip("#")
    if len(clean) == 3:
        clean = "".join(c * 2 for c in clean)
    if len(clean) != 6:
        return (0.0, 0.0, 0.0)
    try:
        r = int(clean[0:2], 16) / 255.0
        g = int(clean[2:4], 16) / 255.0
        b = int(clean[4:6], 16) / 255.0
        return (round(r, 4), round(g, 4), round(b, 4))
    except ValueError:
        return (0.0, 0.0, 0.0)


def normalize_visual_box_to_pdf(
    vx: float,
    vy: float,
    vw: float,
    vh: float,
    media_box: list[float],
    rotation: int,
    coordinate_space: str = "visual_top_left",
) -> tuple[float, float, float, float]:
    """Transform visual coordinates into unrotated PDF MediaBox space (llx, lly, width, height).

    In `visual_top_left`, origin (0,0) is the top-left of the rendered page (after /Rotate),
    x increases right, y increases down.
    In `pdf_bottom_left`, origin is standard unrotated PDF lower-left (media_box[0], media_box[1]).
    """
    x0, y0, x1, y1 = media_box
    if coordinate_space == "pdf_bottom_left":
        return (x0 + vx, y0 + vy, vw, vh)

    rot = rotation % 360
    if rot == 0:
        px = x0 + vx
        py = y1 - vy - vh
        return (px, py, vw, vh)
    if rot == 90:
        # Visual top-left corresponds to PDF (x0 + vy, y0 + vx) rotated clockwise 90 deg
        # Visual page size is (ph, pw)
        px = x0 + vy
        py = y0 + vx
        return (px, py, vh, vw)
    if rot == 180:
        px = x1 - vx - vw
        py = y0 + vy
        return (px, py, vw, vh)
    if rot == 270:
        px = x1 - vy - vh
        py = y1 - vx - vw
        return (px, py, vh, vw)

    return (x0 + vx, y1 - vy - vh, vw, vh)


def serialize_pdf(
    objects: dict[int, tuple[int, bytes]],
    catalog_id: int,
    info_id: int | None = None,
) -> bytes:
    """Serialize all indirect objects into a compliant ISO 32000-1 PDF byte stream."""
    out = bytearray()
    out.extend(b"%PDF-1.7\n%\xff\xff\xff\xff\n")

    offsets: dict[int, int] = {}
    sorted_ids = sorted(objects.keys())
    max_id = max(sorted_ids) if sorted_ids else 0

    for obj_id in sorted_ids:
        gen, body = objects[obj_id]
        offsets[obj_id] = len(out)
        out.extend(f"{obj_id} {gen} obj\n".encode("ascii"))
        out.extend(body)
        out.extend(b"\nendobj\n")

    xref_offset = len(out)
    total_size = max_id + 1
    out.extend(f"xref\n0 {total_size}\n0000000000 65535 f \n".encode("ascii"))

    for obj_id in range(1, total_size):
        if obj_id in offsets:
            out.extend(f"{offsets[obj_id]:010d} 00000 n \n".encode("ascii"))
        else:
            out.extend(b"0000000000 65535 f \n")

    info_entry = f" /Info {info_id} 0 R" if info_id and info_id in objects else ""
    out.extend(
        f"trailer\n<< /Size {total_size} /Root {catalog_id} 0 R{info_entry} >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def serialize_rebuilt_pdf(
    objects: dict[int, tuple[int, bytes]],
    root_id: int,
    info_id: int | str | None = None,
) -> bytes:
    """Convenience alias for serialize_pdf accepting root_id and int/str info_id."""
    parsed_info: int | None = None
    if info_id is not None:
        try:
            parsed_info = int(info_id)
        except (ValueError, TypeError):
            parsed_info = None
    return serialize_pdf(objects, catalog_id=root_id, info_id=parsed_info)
