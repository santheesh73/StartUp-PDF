"""Standard ISO 32000-1 PDF Processing Engine Adapter.

Implements a 100% permissive (MIT/BSD-compatible) pure-Python PDF manipulation engine.
Strictly avoids viral copyleft libraries (such as AGPLv3 MuPDF / PyMuPDF) to preserve
commercial compliance and security boundaries.

Supports:
- Document structural inspection and validation
- Page tree resolution and page count verification
- Page rotation ('rotate-pdf') with ISO 32000-1 /Rotate attribute updates
- Deep output verification: re-parses output and proves invariant satisfaction
"""

import re
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging import logger
from app.engines.interfaces.engine import BackendPdfEngine


class PdfParsingError(ValueError):
    """Raised when PDF syntax or structure violates ISO 32000-1."""
    pass


class OutputValidationError(ValueError):
    """Raised when output artifact fails post-transformation invariant check."""
    pass


class StandardPdfEngine(BackendPdfEngine):
    """Permissive ISO 32000-1 PDF processing engine."""

    SUPPORTED_TOOLS = {"rotate-pdf"}

    @property
    def name(self) -> str:
        return "StandardPdfEngine (ISO 32000-1 Permissive Pure Python)"

    @property
    def is_available(self) -> bool:
        return True

    def supports_tool(self, tool_id: str) -> bool:
        return tool_id in self.SUPPORTED_TOOLS

    # --------------------------------------------------------------------------
    # ISO 32000-1 Structural Lexing & Parsing Helpers
    # --------------------------------------------------------------------------

    @staticmethod
    def _validate_pdf_header(content: bytes) -> str:
        header_idx = content.find(b"%PDF-")
        if header_idx == -1 or header_idx > 1024:
            raise PdfParsingError("Missing or misplaced %PDF- header magic bytes.")
        end_header = content.find(b"\n", header_idx)
        if end_header == -1:
            end_header = len(content)
        version_line = content[header_idx:end_header].decode("latin-1", errors="replace").strip()
        return version_line

    @staticmethod
    def _find_startxref(content: bytes) -> int:
        idx = content.rfind(b"startxref")
        if idx == -1:
            raise PdfParsingError("Invalid PDF: missing 'startxref' token.")
        lines = content[idx:].splitlines()
        if len(lines) < 2:
            raise PdfParsingError("Invalid PDF: incomplete startxref block.")
        try:
            return int(lines[1].strip())
        except ValueError as err:
            raise PdfParsingError(f"Invalid startxref offset: {lines[1]!r}") from err

    @staticmethod
    def _extract_objects(content: bytes) -> dict[int, tuple[int, bytes]]:
        """Extract indirect objects mapping obj_id -> (generation, body_bytes)."""
        pattern = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)endobj", re.DOTALL)
        objects: dict[int, tuple[int, bytes]] = {}
        for match in pattern.finditer(content):
            obj_id = int(match.group(1))
            gen = int(match.group(2))
            body = match.group(3).strip()
            objects[obj_id] = (gen, body)
        if not objects:
            raise PdfParsingError("No indirect PDF objects found in document.")
        return objects

    @staticmethod
    def _find_catalog_obj_id(objects: dict[int, tuple[int, bytes]], content: bytes) -> int:
        # Check trailer first
        trailer_idx = content.rfind(b"trailer")
        if trailer_idx != -1:
            trailer_chunk = content[trailer_idx : trailer_idx + 1024]
            root_match = re.search(rb"/Root\s+(\d+)\s+(\d+)\s+R", trailer_chunk)
            if root_match:
                return int(root_match.group(1))

        # Fallback: search objects with /Type /Catalog
        for obj_id, (_, body) in objects.items():
            if b"/Catalog" in body and b"/Pages" in body:
                return obj_id
        raise PdfParsingError("Could not locate PDF Document Catalog (/Root).")

    @classmethod
    def _resolve_page_ids(
        cls,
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
        if b"/Type /Page" in body and b"/Type /Pages" not in body:
            return [pages_node_id]

        kids_match = re.search(rb"/Kids\s*\[(.*?)\]", body, re.DOTALL)
        if not kids_match:
            return []

        kids_text = kids_match.group(1)
        ref_pattern = re.compile(rb"(\d+)\s+(\d+)\s+R")
        page_ids: list[int] = []
        for ref in ref_pattern.finditer(kids_text):
            child_id = int(ref.group(1))
            if child_id in objects:
                child_body = objects[child_id][1]
                if b"/Type /Pages" in child_body:
                    page_ids.extend(cls._resolve_page_ids(objects, child_id, visited))
                else:
                    page_ids.append(child_id)
        return page_ids

    @classmethod
    def inspect_pdf(cls, content: bytes) -> dict[str, Any]:
        """Perform non-destructive structural inspection of a PDF document."""
        version = cls._validate_pdf_header(content)
        objects = cls._extract_objects(content)
        catalog_id = cls._find_catalog_obj_id(objects, content)

        catalog_body = objects[catalog_id][1]
        pages_match = re.search(rb"/Pages\s+(\d+)\s+(\d+)\s+R", catalog_body)
        if not pages_match:
            raise PdfParsingError("Document Catalog missing /Pages reference.")
        pages_root_id = int(pages_match.group(1))

        page_ids = cls._resolve_page_ids(objects, pages_root_id)
        if not page_ids:
            # Fallback scan for /Type /Page objects
            page_ids = [
                oid for oid, (_, b) in objects.items()
                if b"/Type /Page" in b and b"/Type /Pages" not in b
            ]

        rotations: list[int] = []
        for pid in page_ids:
            _, pbody = objects[pid]
            rot_match = re.search(rb"/Rotate\s+(-?\d+)", pbody)
            rotations.append(int(rot_match.group(1)) % 360 if rot_match else 0)

        is_encrypted = any(b"/Encrypt" in b for _, b in objects.values())

        return {
            "version": version,
            "pageCount": len(page_ids),
            "pageObjectIds": page_ids,
            "pageRotations": rotations,
            "isEncrypted": is_encrypted,
            "catalogId": catalog_id,
            "pagesRootId": pages_root_id,
        }

    # --------------------------------------------------------------------------
    # Transformation Execution: rotate-pdf
    # --------------------------------------------------------------------------

    async def process_job(
        self,
        tool_id: str,
        input_paths: list[str],
        output_path: str,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute server-side PDF manipulation job."""
        if tool_id != "rotate-pdf":
            raise NotImplementedError(
                f"Tool '{tool_id}' is not supported by {self.name}."
            )

        if not input_paths:
            raise ValueError("No input files provided for PDF rotation.")

        source_path = Path(input_paths[0])
        if not source_path.is_file():
            raise FileNotFoundError(f"Input file not found: {source_path}")

        # 1. Parse and validate options
        raw_angle = parameters.get("angle", 90)
        try:
            angle = int(raw_angle)
        except (ValueError, TypeError) as err:
            raise ValueError(f"Invalid rotation angle: {raw_angle!r}") from err

        if angle % 90 != 0:
            raise ValueError(f"Rotation angle must be a multiple of 90 degrees (got {angle}).")
        normalized_angle = angle % 360

        target_pages_param = parameters.get("pages")  # None, "all", or list of 1-based page numbers

        # 2. Read and parse input
        input_bytes = source_path.read_bytes()
        inspection = self.inspect_pdf(input_bytes)
        page_count = inspection["pageCount"]
        page_ids = inspection["pageObjectIds"]
        existing_rotations = inspection["pageRotations"]

        if page_count == 0:
            raise PdfParsingError("Source document contains 0 renderable pages.")

        if page_count > settings.MAX_PAGES_PER_JOB:
            raise ValueError(
                f"Document page count ({page_count}) exceeds limit of "
                f"{settings.MAX_PAGES_PER_JOB} pages."
            )

        # 3. Determine target pages
        if target_pages_param is None or target_pages_param == "all":
            selected_indices = list(range(page_count))
        elif isinstance(target_pages_param, list):
            selected_indices = []
            for p in target_pages_param:
                p_num = int(p)
                if p_num < 1 or p_num > page_count:
                    raise ValueError(
                        f"Page number {p_num} out of bounds (1..{page_count})."
                    )
                selected_indices.append(p_num - 1)
        else:
            raise ValueError(f"Invalid 'pages' parameter format: {target_pages_param!r}")

        # 4. Compute updated rotations
        new_rotations: list[int] = list(existing_rotations)
        for idx in selected_indices:
            new_rotations[idx] = (existing_rotations[idx] + normalized_angle) % 360

        # 5. Extract and update objects
        objects = self._extract_objects(input_bytes)

        for idx, page_id in enumerate(page_ids):
            gen, body = objects[page_id]
            target_rot = new_rotations[idx]

            # Update or insert /Rotate attribute in /Page dictionary
            if re.search(rb"/Rotate\s+-?\d+", body):
                updated_body = re.sub(
                    rb"/Rotate\s+-?\d+",
                    f"/Rotate {target_rot}".encode("ascii"),
                    body,
                )
            else:
                # Insert right after opening <<
                dict_start = body.find(b"<<")
                if dict_start != -1:
                    insert_pos = dict_start + 2
                    insert_bytes = f" /Rotate {target_rot} ".encode("ascii")
                    updated_body = body[:insert_pos] + insert_bytes + body[insert_pos:]
                else:
                    updated_body = body

            objects[page_id] = (gen, updated_body)

        # 6. Serialize updated ISO 32000-1 document
        output_bytes = self._serialize_pdf(objects, inspection["catalogId"], input_bytes)

        # 7. Write to output file
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(output_bytes)

        # 8. Deep Output Invariant Verification
        self._verify_output_invariants(
            output_bytes=output_bytes,
            expected_page_count=page_count,
            expected_rotations=new_rotations,
        )

        logger.info(
            "Successfully rotated PDF '%s' (pages=%d, angle=%d, output_size=%d bytes)",
            source_path.name,
            page_count,
            angle,
            len(output_bytes),
        )

        return {
            "toolId": "rotate-pdf",
            "pageCount": page_count,
            "rotatedPages": [i + 1 for i in selected_indices],
            "angle": normalized_angle,
            "outputSizeBytes": len(output_bytes),
            "engine": self.name,
        }

    # --------------------------------------------------------------------------
    # Output Serialization & Verification
    # --------------------------------------------------------------------------

    @staticmethod
    def _serialize_pdf(
        objects: dict[int, tuple[int, bytes]],
        catalog_id: int,
        original_bytes: bytes,
    ) -> bytes:
        """Serialize a full ISO 32000-1 document with reconstructed xref table."""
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
                out.extend(b"0000000000 00000 f \n")

        out.extend(
            f"trailer\n<< /Size {total_size} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
        )
        return bytes(out)

    def _verify_output_invariants(
        self,
        output_bytes: bytes,
        expected_page_count: int,
        expected_rotations: list[int],
    ) -> None:
        """Deep invariant check re-opening and validating the output document."""
        if len(output_bytes) < 64:
            raise OutputValidationError("Generated PDF is suspiciously empty or truncated.")

        try:
            inspected = self.inspect_pdf(output_bytes)
        except Exception as err:
            raise OutputValidationError(
                f"Generated PDF failed structural ISO 32000-1 re-parsing check: {err}"
            ) from err

        actual_page_count = inspected["pageCount"]
        if actual_page_count != expected_page_count:
            raise OutputValidationError(
                f"Page count mismatch in output: expected {expected_page_count}, "
                f"got {actual_page_count}."
            )

        actual_rotations = inspected["pageRotations"]
        if actual_rotations != expected_rotations:
            raise OutputValidationError(
                f"Page rotation mismatch in output: expected {expected_rotations}, "
                f"got {actual_rotations}."
            )
