"""Sample PDF test fixtures generator conforming to ISO 32000-1."""


class SamplePdfFixtures:
    """Generate deterministic, valid ISO 32000-1 PDF byte payloads for testing."""

    @classmethod
    def create_single_page_pdf(
        cls,
        title: str = "Single Page Test",
        width: float = 612.0,
        height: float = 792.0,
        rotation: int = 0,
    ) -> bytes:
        return cls.create_multi_page_pdf(
            1,
            title=title,
            page_geometries=[(width, height, rotation)],
        )

    @classmethod
    def create_multi_page_pdf(
        cls,
        page_count: int,
        title: str = "Multi-Page Test Document",
        author: str = "Antigravity QA",
        page_geometries: list[tuple[float, float, int]] | None = None,
    ) -> bytes:
        out = bytearray()
        out.extend(b"%PDF-1.7\n%\xff\xff\xff\xff\n")

        offsets: list[int] = []

        # Obj 1: Catalog
        offsets.append(len(out))
        out.extend(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

        # Obj 2: Pages root
        kids = " ".join(f"{i + 3} 0 R" for i in range(page_count))
        offsets.append(len(out))
        pages_obj = (
            f"2 0 obj\n"
            f"<< /Type /Pages /Count {page_count} /Kids [ {kids} ] >>\n"
            f"endobj\n"
        )
        out.extend(pages_obj.encode("ascii"))

        # Obj 3..(2 + page_count): Page objects
        for i in range(page_count):
            if page_geometries and i < len(page_geometries):
                width, height, rot = page_geometries[i]
            else:
                width, height, rot = (612.0, 792.0, 0)

            offsets.append(len(out))
            page_obj = (
                f"{i + 3} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 {width} {height} ] "
                f"/Rotate {rot} >>\n"
                f"endobj\n"
            )
            out.extend(page_obj.encode("ascii"))

        # Info Object: 3 + page_count
        info_id = 3 + page_count
        offsets.append(len(out))
        info_obj = (
            f"{info_id} 0 obj\n"
            f"<< /Title ({title}) /Author ({author}) /Producer (Startup-PDF Engine) >>\n"
            f"endobj\n"
        )
        out.extend(info_obj.encode("ascii"))

        # Cross reference table
        xref_offset = len(out)
        total_objs = info_id + 1
        out.extend(f"xref\n0 {total_objs}\n0000000000 65535 f \n".encode("ascii"))
        for offset in offsets:
            out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

        # Trailer
        trailer_block = (
            f"trailer\n<< /Size {total_objs} /Root 1 0 R /Info {info_id} 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        )
        out.extend(trailer_block.encode("ascii"))

        return bytes(out)

    @classmethod
    def create_text_pdf(
        cls,
        text: str = "Hello, Startup-PDF!",
        title: str = "Text Test Document",
    ) -> bytes:
        """Create a valid PDF containing extractable text in a content stream."""
        content = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET\n".encode("latin-1")
        length = len(content)

        out = bytearray()
        out.extend(b"%PDF-1.7\n%\xff\xff\xff\xff\n")
        offsets: list[int] = []

        # 1: Catalog
        offsets.append(len(out))
        out.extend(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

        # 2: Pages root
        offsets.append(len(out))
        out.extend(b"2 0 obj\n<< /Type /Pages /Count 1 /Kids [ 3 0 R ] >>\nendobj\n")

        # 3: Page
        offsets.append(len(out))
        out.extend(
            b"3 0 obj\n"
            b"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
            b"/Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>\n"
            b"endobj\n"
        )

        # 4: Contents stream
        offsets.append(len(out))
        out.extend(
            f"4 0 obj\n<< /Length {length} >>\nstream\n".encode("ascii")
            + content
            + b"endstream\nendobj\n"
        )

        # 5: Font
        offsets.append(len(out))
        out.extend(
            b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        )

        # 6: Info
        offsets.append(len(out))
        info_str = f"6 0 obj\n<< /Title ({title}) /Producer (Startup-PDF Engine) >>\nendobj\n"
        out.extend(info_str.encode("ascii"))

        xref_offset = len(out)
        total_objs = 7
        out.extend(f"xref\n0 {total_objs}\n0000000000 65535 f \n".encode("ascii"))
        for offset in offsets:
            out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

        out.extend(
            f"trailer\n<< /Size {total_objs} /Root 1 0 R /Info 6 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
        )
        return bytes(out)

    @classmethod
    def create_corrupt_pdf(cls) -> bytes:
        """Return non-PDF invalid byte sequence."""
        return b"This is plainly not a PDF document payload. No magic bytes here."

    @classmethod
    def create_truncated_pdf(cls) -> bytes:
        """Return PDF with magic bytes but broken structure without startxref or EOF."""
        return b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
