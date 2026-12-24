"""Writes small PDFs from hand-made objects."""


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
