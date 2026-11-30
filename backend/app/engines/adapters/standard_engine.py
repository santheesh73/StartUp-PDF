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
from app.engines.editing.editor import PdfEditingEngine
from app.engines.forms.acroform import PdfFormEngine
from app.engines.interfaces.engine import BackendPdfEngine
from app.engines.optimization.compression import PdfCompressionEngine
from app.engines.security.crypto import PdfSecurityEngine
from app.engines.security.ocr import OcrEngineAdapter
from app.engines.security.redaction import PdfRedactionEngine
from app.engines.security.repair import PdfRepairEngine
from app.schemas.optimization import CompressionParameters, CompressionProfile


class PdfParsingError(ValueError):
    """Raised when PDF syntax or structure violates ISO 32000-1."""
    pass


class OutputValidationError(ValueError):
    """Raised when output artifact fails post-transformation invariant check."""
    pass


class StandardPdfEngine(BackendPdfEngine):
    """Permissive ISO 32000-1 PDF processing engine."""

    SUPPORTED_TOOLS = {
        "merge-pdf",
        "split-pdf",
        "rotate-pdf",
        "organize-pages",
        "remove-pages",
        "extract-pages",
        "page-numbers",
        "watermark",
        "crop-pdf",
        "pdf-to-jpg",
        "repair-pdf",
        "unlock-pdf",
        "protect-pdf",
        "redact-pdf",
        "ocr-pdf",
        "scan-to-pdf",
        "edit-pdf",
        "pdf-forms",
        "sign-pdf",
        "compare-pdf",
    }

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
    # Page Selection & Tree Manipulation Helpers
    # --------------------------------------------------------------------------

    @classmethod
    def _parse_page_selection(cls, target_pages_param: Any, page_count: int) -> list[int]:
        """Parse target pages parameter into a sorted, deduplicated list of 0-based page indices.

        Supports:
        - None or 'all' -> all pages
        - 'odd' -> odd-numbered pages (1-based: 1, 3, 5...)
        - 'even' -> even-numbered pages (1-based: 2, 4, 6...)
        - Range string e.g. '1-3, 5' or '1; 2; 3'
        - list/tuple of integers or string numbers
        """
        if target_pages_param is None or target_pages_param == "all":
            return list(range(page_count))

        if isinstance(target_pages_param, str):
            trimmed = target_pages_param.strip().lower()
            if trimmed == "all" or not trimmed:
                return list(range(page_count))
            if trimmed == "odd":
                return [i for i in range(page_count) if (i + 1) % 2 != 0]
            if trimmed == "even":
                return [i for i in range(page_count) if (i + 1) % 2 == 0]

            tokens = re.split(r"[,;\s]+", target_pages_param.strip())
            selected: set[int] = set()
            for token in tokens:
                if not token:
                    continue
                if "-" in token:
                    parts = token.split("-")
                    if len(parts) != 2:
                        raise ValueError(f"Invalid page range token: {token!r}")
                    try:
                        start_n = int(parts[0].strip())
                        end_n = int(parts[1].strip())
                    except ValueError as err:
                        raise ValueError(f"Invalid integer in page range: {token!r}") from err
                    if start_n < 1 or end_n > page_count or start_n > end_n:
                        raise ValueError(
                            f"Page range '{token}' is out of document bounds (1..{page_count})."
                        )
                    for p in range(start_n, end_n + 1):
                        selected.add(p - 1)
                else:
                    try:
                        p = int(token.strip())
                    except ValueError as err:
                        raise ValueError(f"Invalid page number token: {token!r}") from err
                    if p < 1 or p > page_count:
                        raise ValueError(f"Page number {p} out of bounds (1..{page_count}).")
                    selected.add(p - 1)
            return sorted(selected)

        if isinstance(target_pages_param, (list, tuple)):
            selected = set()
            for item in target_pages_param:
                try:
                    p = int(item)
                except (ValueError, TypeError) as err:
                    raise ValueError(f"Invalid page number in list: {item!r}") from err
                if p < 1 or p > page_count:
                    raise ValueError(f"Page number {p} out of bounds (1..{page_count}).")
                selected.add(p - 1)
            return sorted(selected)

        raise ValueError(f"Invalid 'pages' parameter format: {target_pages_param!r}")

    @staticmethod
    def _update_pages_root(pages_body: bytes, new_page_ids: list[int]) -> bytes:
        """Update or replace the /Kids array and /Count attribute in a /Pages dictionary."""
        new_kids_str = " ".join(f"{pid} 0 R" for pid in new_page_ids)
        new_kids_bytes = f"/Kids [ {new_kids_str} ]".encode("ascii")
        new_count_bytes = f"/Count {len(new_page_ids)}".encode("ascii")

        if re.search(rb"/Kids\s*\[.*?\]", pages_body, re.DOTALL):
            updated = re.sub(rb"/Kids\s*\[.*?\]", new_kids_bytes, pages_body, flags=re.DOTALL)
        else:
            dict_end = pages_body.rfind(b">>")
            if dict_end != -1:
                updated = (
                    pages_body[:dict_end] + b" " + new_kids_bytes + b" " + pages_body[dict_end:]
                )
            else:
                updated = pages_body + b" " + new_kids_bytes

        if re.search(rb"/Count\s+\d+", updated):
            updated = re.sub(rb"/Count\s+\d+", new_count_bytes, updated)
        else:
            dict_end = updated.rfind(b">>")
            if dict_end != -1:
                updated = updated[:dict_end] + b" " + new_count_bytes + b" " + updated[dict_end:]
            else:
                updated = updated + b" " + new_count_bytes

        return updated

    @staticmethod
    def _ensure_parent_ref(page_body: bytes, pages_root_id: int) -> bytes:
        """Ensure /Page dictionary has /Parent pointing to pages_root_id."""
        parent_bytes = f"/Parent {pages_root_id} 0 R".encode("ascii")
        if re.search(rb"/Parent\s+\d+\s+\d+\s+R", page_body):
            return re.sub(rb"/Parent\s+\d+\s+\d+\s+R", parent_bytes, page_body)
        dict_start = page_body.find(b"<<")
        if dict_start != -1:
            pos = dict_start + 2
            return page_body[:pos] + b" " + parent_bytes + b" " + page_body[pos:]
        return page_body

    # --------------------------------------------------------------------------
    # Transformation Execution: rotate-pdf, organize-pages, remove-pages, extract-pages
    # --------------------------------------------------------------------------

    async def process_job(
        self,
        tool_id: str,
        input_paths: list[str],
        output_path: str,
        parameters: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute server-side PDF manipulation job."""
        if tool_id not in self.SUPPORTED_TOOLS:
            raise NotImplementedError(
                f"Tool '{tool_id}' is not supported by {self.name}."
            )

        if not input_paths:
            raise ValueError(f"No input files provided for tool '{tool_id}'.")

        source_path = Path(input_paths[0])
        if not source_path.is_file():
            raise FileNotFoundError(f"Input file not found: {source_path}")

        # ----------------------------------------------------------------------
        # Pre-Phase 15 Completed Page & Image Operations
        # ----------------------------------------------------------------------
        if tool_id == "merge-pdf":
            from app.engines.page_operations import merge_pdfs

            out_bytes, meta = merge_pdfs([Path(p) for p in input_paths])
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(out_bytes)
            meta["outputSizeBytes"] = len(out_bytes)
            meta["engine"] = self.name
            return meta

        if tool_id in ("split-pdf", "page-numbers", "watermark", "crop-pdf", "pdf-to-jpg"):
            from app.engines.page_operations import (
                add_page_numbers,
                add_watermark,
                crop_pdf,
                pdf_to_jpg,
                split_pdf,
            )

            raw_bytes = source_path.read_bytes()
            dispatch_map = {
                "split-pdf": split_pdf,
                "page-numbers": add_page_numbers,
                "watermark": add_watermark,
                "crop-pdf": crop_pdf,
                "pdf-to-jpg": pdf_to_jpg,
            }
            out_bytes, meta = dispatch_map[tool_id](raw_bytes, parameters)
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(out_bytes)
            meta["outputSizeBytes"] = len(out_bytes)
            meta["engine"] = self.name
            return meta

        # ----------------------------------------------------------------------
        # Phase 13 Advanced PDF Compression Dispatch
        # ----------------------------------------------------------------------
        if tool_id == "compress-pdf":
            input_bytes = source_path.read_bytes()
            prof_str = parameters.get("profile", "recommended")
            try:
                prof = CompressionProfile(prof_str)
            except ValueError:
                prof = CompressionProfile.RECOMMENDED

            comp_params = CompressionParameters(
                profile=prof,
                compressionLevel=int(parameters.get("compressionLevel", 9)),
                downsampleImages=bool(parameters.get("downsampleImages", True)),
                targetDpi=int(parameters.get("targetDpi", 150)),
                imageQuality=int(parameters.get("imageQuality", 75)),
                stripMetadata=bool(parameters.get("stripMetadata", False)),
                removeUnusedObjects=bool(parameters.get("removeUnusedObjects", True)),
            )
            opt_bytes, comp_report = PdfCompressionEngine.compress(input_bytes, comp_params)
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(opt_bytes)
            return {
                "toolId": "compress-pdf",
                "originalSizeBytes": comp_report.originalSizeBytes,
                "outputSizeBytes": comp_report.optimizedSizeBytes,
                "bytesSaved": comp_report.bytesSaved,
                "percentChange": comp_report.percentChange,
                "profile": comp_report.compressionProfile,
                "operationsApplied": comp_report.operationsApplied,
                "warnings": comp_report.qualityWarnings,
                "hasSignatures": comp_report.hasSignatures,
                "signatureWarning": comp_report.signatureWarning,
                "engine": self.name,
            }

        # ----------------------------------------------------------------------
        # Phase 10 Special Tool Dispatches (prior to standard inspect_pdf)
        # ----------------------------------------------------------------------
        if tool_id == "repair-pdf":
            input_bytes = source_path.read_bytes()
            repair_res = PdfRepairEngine.repair(input_bytes)
            if repair_res.status == "not_recoverable":
                raise ValueError(
                    f"Document recovery failed: {'; '.join(repair_res.warnings)}"
                )
            output_bytes = repair_res.output_bytes
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(output_bytes)
            return {
                "toolId": "repair-pdf",
                "status": repair_res.status,
                "pageCount": repair_res.page_count,
                "salvagedObjects": repair_res.salvaged_objects_count,
                "warnings": repair_res.warnings,
                "outputSizeBytes": len(output_bytes),
                "engine": self.name,
            }

        if tool_id == "unlock-pdf":
            input_bytes = source_path.read_bytes()
            password = parameters.get("password", "")
            dec_res = PdfSecurityEngine.unlock_pdf(input_bytes, password=password)
            output_bytes = dec_res.decrypted_bytes
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(output_bytes)
            return {
                "toolId": "unlock-pdf",
                "unlocked": True,
                "pageCount": dec_res.page_count,
                "wasEncrypted": dec_res.was_encrypted,
                "warnings": dec_res.warnings,
                "outputSizeBytes": len(output_bytes),
                "engine": self.name,
            }

        if tool_id == "protect-pdf":
            input_bytes = source_path.read_bytes()
            user_pwd = parameters.get("password") or parameters.get("userPassword") or ""
            owner_pwd = parameters.get("ownerPassword")
            perm = parameters.get("permissions")
            enc_res = PdfSecurityEngine.encrypt_pdf(
                input_bytes,
                user_password=user_pwd,
                owner_password=owner_pwd,
                permissions=perm,
            )
            output_bytes = enc_res.encrypted_bytes
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(output_bytes)
            return {
                "toolId": "protect-pdf",
                "encrypted": True,
                "keyLength": enc_res.key_length,
                "permissions": enc_res.permissions,
                "outputSizeBytes": len(output_bytes),
                "engine": self.name,
            }

        if tool_id == "redact-pdf":
            input_bytes = source_path.read_bytes()
            target_text = (
                parameters.get("targetText")
                or parameters.get("text")
                or parameters.get("terms")
            )
            regions = parameters.get("regions")
            sanitize_meta = parameters.get("sanitizeMetadata", True)
            redact_res = PdfRedactionEngine.redact(
                input_bytes,
                target_text=target_text,
                regions=regions,
                sanitize_metadata=sanitize_meta,
            )
            output_bytes = redact_res.output_bytes
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(output_bytes)
            return {
                "toolId": "redact-pdf",
                "pageCount": redact_res.page_count,
                "redactionsApplied": redact_res.redactions_applied,
                "metadataSanitized": redact_res.metadata_sanitized,
                "purgedTerms": redact_res.purged_terms,
                "outputSizeBytes": len(output_bytes),
                "engine": self.name,
            }

        if tool_id == "ocr-pdf":
            input_bytes = source_path.read_bytes()
            language = parameters.get("language", "eng")
            recognized_texts = parameters.get("recognizedTexts") or {}
            insp = OcrEngineAdapter.inspect_document(input_bytes)
            if not OcrEngineAdapter.is_engine_installed() and not recognized_texts:
                warnings = [
                    "Native OCR engine binary (tesseract) is not installed on server. "
                    "Existing text layer and page appearance preserved without fabricating text."
                ]
                output_bytes = input_bytes
                text_layer_added = False
            else:
                warnings = []
                if recognized_texts:
                    output_bytes = OcrEngineAdapter.embed_searchable_text_layer(
                        input_bytes,
                        recognized_texts={int(k): str(v) for k, v in recognized_texts.items()},
                    )
                    text_layer_added = True
                else:
                    output_bytes = input_bytes
                    text_layer_added = False

            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(output_bytes)
            return {
                "toolId": "ocr-pdf",
                "pageCount": insp.page_count,
                "language": language,
                "searchableTextLayer": text_layer_added or insp.has_extractable_text,
                "needsOcr": insp.needs_ocr,
                "warnings": warnings,
                "outputSizeBytes": len(output_bytes),
                "engine": self.name,
            }

        if tool_id == "scan-to-pdf":
            from app.engines.conversion.image_pdf import JpgToPdfConverter

            conv = JpgToPdfConverter()
            img_paths = [Path(p) for p in input_paths]
            conv_res = await conv.convert(img_paths, Path(output_path), parameters)
            if parameters.get("ocr") and parameters.get("recognizedTexts"):
                pdf_bytes = Path(output_path).read_bytes()
                rec = parameters["recognizedTexts"]
                pdf_bytes = OcrEngineAdapter.embed_searchable_text_layer(
                    pdf_bytes,
                    recognized_texts={int(k): str(v) for k, v in rec.items()},
                )
                Path(output_path).write_bytes(pdf_bytes)

            return {
                "toolId": "scan-to-pdf",
                "pageCount": conv_res.page_count,
                "outputSizeBytes": Path(output_path).stat().st_size,
                "engine": self.name,
            }

        if tool_id == "edit-pdf":
            input_bytes = source_path.read_bytes()
            operations = parameters.get("operations", [])
            edit_res = PdfEditingEngine.apply_edits(input_bytes, operations)
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(edit_res.outputBytes)
            return {
                "toolId": "edit-pdf",
                "appliedOperations": edit_res.appliedOperationsCount,
                "overlaysCount": edit_res.overlayOperationsCount,
                "annotationsCount": edit_res.annotationsAddedCount,
                "pageCount": edit_res.pageCount,
                "warnings": edit_res.warnings,
                "outputSizeBytes": len(edit_res.outputBytes),
                "engine": self.name,
            }

        if tool_id == "pdf-forms":
            input_bytes = source_path.read_bytes()
            field_values = parameters.get("fieldValues") or parameters.get("fields") or {}
            flatten = bool(parameters.get("flatten", False))
            form_res = PdfFormEngine.fill_forms(input_bytes, field_values, flatten=flatten)
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(form_res.outputBytes)
            return {
                "toolId": "pdf-forms",
                "fieldsUpdated": form_res.updatedFieldsCount,
                "isFlattened": form_res.flattened,
                "fieldsRemaining": form_res.fieldsRemaining,
                "warnings": form_res.warnings,
                "outputSizeBytes": len(form_res.outputBytes),
                "engine": self.name,
            }

        if tool_id == "sign-pdf":
            import base64

            from app.engines.security.signatures import (
                DigitalSignatureOptions,
                PdfSignatureEngine,
                VisualSignatureOptions,
            )

            input_bytes = source_path.read_bytes()
            mode = parameters.get("mode", "visual")

            visual_opts = None
            vis_param = parameters.get("visual") or parameters.get("visualSignature")
            if vis_param or mode == "visual":
                vp = vis_param or parameters
                img_bytes = None
                img_b64 = vp.get("imageBase64")
                if img_b64:
                    if "," in img_b64:
                        img_b64 = img_b64.split(",", 1)[1]
                    try:
                        img_bytes = base64.b64decode(img_b64)
                    except Exception:
                        pass
                sig_type = str(
                    vp.get("signatureType", "typed" if vp.get("signerName") else "drawn")
                )
                visual_opts = VisualSignatureOptions(
                    pageNumber=int(vp.get("pageNumber") or vp.get("page", 1)),
                    x=float(vp.get("x", 72.0)),
                    y=float(vp.get("y", 72.0)),
                    width=float(vp.get("width", 160.0)),
                    height=float(vp.get("height", 60.0)),
                    signatureType=sig_type,
                    signerName=str(vp.get("signerName", "Authorized Signer")),
                    imageBytes=img_bytes,
                )

            if mode == "digital":
                cert_pem = None
                key_pem = None
                if parameters.get("certPem"):
                    cert_pem = str(parameters["certPem"]).encode("utf-8")
                if parameters.get("keyPem"):
                    key_pem = str(parameters["keyPem"]).encode("utf-8")

                dig_opts = DigitalSignatureOptions(
                    signerName=str(parameters.get("signerName", "Authorized Signer")),
                    reason=str(parameters.get("reason", "Document approval")),
                    location=str(parameters.get("location", "Startup-PDF Privacy Engine")),
                    contactInfo=parameters.get("contactInfo"),
                    certPemOrDer=cert_pem,
                    keyPemOrDer=key_pem,
                    keyPassword=parameters.get("keyPassword"),
                    visualSignature=visual_opts,
                )
                output_bytes = PdfSignatureEngine.sign_digitally(input_bytes, dig_opts)
            else:
                if not visual_opts:
                    visual_opts = VisualSignatureOptions(signerName="Authorized Signer")
                output_bytes = PdfSignatureEngine.sign_visually(input_bytes, visual_opts)

            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(output_bytes)
            return {
                "toolId": "sign-pdf",
                "signingMode": mode,
                "isDigitallySigned": mode == "digital",
                "outputSizeBytes": len(output_bytes),
                "engine": self.name,
            }

        if tool_id == "compare-pdf":
            from app.engines.security.comparison import PdfComparisonEngine

            if len(input_paths) < 2:
                raise ValueError("Compare PDF requires two input document paths.")

            doc1_bytes = Path(input_paths[0]).read_bytes()
            doc2_bytes = Path(input_paths[1]).read_bytes()

            fn1 = Path(input_paths[0]).name
            fn2 = Path(input_paths[1]).name

            report = PdfComparisonEngine.compare_documents(
                doc1_bytes,
                doc2_bytes,
                doc1_filename=fn1,
                doc2_filename=fn2,
            )
            report_pdf = PdfComparisonEngine.generate_report_pdf(report)
            dest = Path(output_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(report_pdf)

            return {
                "toolId": "compare-pdf",
                "overallSimilarityPercent": report.overallSimilarityPercent,
                "doc1PageCount": report.doc1PageCount,
                "doc2PageCount": report.doc2PageCount,
                "identicalPagesCount": report.identicalPagesCount,
                "modifiedPagesCount": report.modifiedPagesCount,
                "addedPagesCount": report.addedPagesCount,
                "removedPagesCount": report.removedPagesCount,
                "summary": report.summary,
                "outputSizeBytes": len(report_pdf),
                "engine": self.name,
            }

        # 1. Read and parse input document for standard page operations
        input_bytes = source_path.read_bytes()
        inspection = self.inspect_pdf(input_bytes)

        page_count = inspection["pageCount"]
        page_ids = inspection["pageObjectIds"]
        existing_rotations = inspection["pageRotations"]
        catalog_id = inspection["catalogId"]
        pages_root_id = inspection["pagesRootId"]

        if page_count == 0:
            raise PdfParsingError("Source document contains 0 renderable pages.")

        if page_count > settings.MAX_PAGES_PER_JOB:
            raise ValueError(
                f"Document page count ({page_count}) exceeds limit of "
                f"{settings.MAX_PAGES_PER_JOB} pages."
            )

        objects = self._extract_objects(input_bytes)

        # 2. Dispatch based on tool_id
        if tool_id == "rotate-pdf":
            raw_angle = parameters.get("angle", 90)
            try:
                angle = int(raw_angle)
            except (ValueError, TypeError) as err:
                raise ValueError(f"Invalid rotation angle: {raw_angle!r}") from err

            if angle % 90 != 0:
                raise ValueError(f"Rotation angle must be a multiple of 90 degrees (got {angle}).")
            normalized_angle = angle % 360

            target_pages_param = parameters.get("pages")
            selected_indices = self._parse_page_selection(target_pages_param, page_count)

            new_rotations: list[int] = list(existing_rotations)
            for idx in selected_indices:
                new_rotations[idx] = (existing_rotations[idx] + normalized_angle) % 360

            for idx, page_id in enumerate(page_ids):
                gen, body = objects[page_id]
                target_rot = new_rotations[idx]
                if re.search(rb"/Rotate\s+-?\d+", body):
                    updated_body = re.sub(
                        rb"/Rotate\s+-?\d+",
                        f"/Rotate {target_rot}".encode("ascii"),
                        body,
                    )
                else:
                    dict_start = body.find(b"<<")
                    if dict_start != -1:
                        insert_pos = dict_start + 2
                        insert_bytes = f" /Rotate {target_rot} ".encode("ascii")
                        updated_body = body[:insert_pos] + insert_bytes + body[insert_pos:]
                    else:
                        updated_body = body
                objects[page_id] = (gen, updated_body)

            output_bytes = self._serialize_pdf(objects, catalog_id, input_bytes)
            self._verify_output_invariants(
                output_bytes=output_bytes,
                expected_page_count=page_count,
                expected_rotations=new_rotations,
            )

            result_meta = {
                "toolId": "rotate-pdf",
                "pageCount": page_count,
                "rotatedPages": [i + 1 for i in selected_indices],
                "angle": normalized_angle,
            }

        elif tool_id == "organize-pages":
            raw_order = parameters.get("order") or parameters.get("pages")
            if not raw_order:
                raise ValueError("Missing 'order' parameter for organize-pages.")

            if isinstance(raw_order, str):
                tokens = re.split(r"[,;\s]+", raw_order.strip())
                order = [int(t) for t in tokens if t]
            elif isinstance(raw_order, (list, tuple)):
                order = [int(x) for x in raw_order]
            else:
                raise ValueError(f"Invalid 'order' format: {raw_order!r}")

            if len(order) != page_count or set(order) != set(range(1, page_count + 1)):
                raise ValueError(
                    f"Invalid permutation sequence. Expected exactly pages 1 to {page_count} "
                    f"without duplicates, got {order}."
                )

            new_page_ids = [page_ids[p - 1] for p in order]
            gen, pages_body = objects[pages_root_id]
            updated_pages_body = self._update_pages_root(pages_body, new_page_ids)
            objects[pages_root_id] = (gen, updated_pages_body)

            for pid in new_page_ids:
                p_gen, p_body = objects[pid]
                objects[pid] = (p_gen, self._ensure_parent_ref(p_body, pages_root_id))

            output_bytes = self._serialize_pdf(objects, catalog_id, input_bytes)
            self._verify_output_invariants(
                output_bytes=output_bytes, expected_page_count=page_count
            )

            result_meta = {
                "toolId": "organize-pages",
                "pageCount": page_count,
                "order": order,
            }

        elif tool_id == "remove-pages":
            target_pages_param = parameters.get("pages")
            if not target_pages_param:
                raise ValueError("Missing 'pages' parameter for remove-pages.")

            to_remove = set(self._parse_page_selection(target_pages_param, page_count))
            if not to_remove:
                raise ValueError("No valid pages specified to remove.")

            if len(to_remove) >= page_count:
                raise ValueError(
                    f"Cannot remove all {page_count} pages from document. "
                    "At least one page must remain."
                )

            kept_page_ids = [pid for idx, pid in enumerate(page_ids) if idx not in to_remove]
            gen, pages_body = objects[pages_root_id]
            updated_pages_body = self._update_pages_root(pages_body, kept_page_ids)
            objects[pages_root_id] = (gen, updated_pages_body)

            for pid in kept_page_ids:
                p_gen, p_body = objects[pid]
                objects[pid] = (p_gen, self._ensure_parent_ref(p_body, pages_root_id))

            # Remove unreferenced deleted pages from object dictionary
            for idx in to_remove:
                deleted_pid = page_ids[idx]
                objects.pop(deleted_pid, None)

            output_bytes = self._serialize_pdf(objects, catalog_id, input_bytes)
            self._verify_output_invariants(
                output_bytes=output_bytes, expected_page_count=len(kept_page_ids)
            )

            result_meta = {
                "toolId": "remove-pages",
                "pageCount": len(kept_page_ids),
                "removedPages": [i + 1 for i in sorted(to_remove)],
            }

        elif tool_id == "extract-pages":
            target_pages_param = parameters.get("pages")
            if not target_pages_param:
                raise ValueError("Missing 'pages' parameter for extract-pages.")

            selected_indices = self._parse_page_selection(target_pages_param, page_count)
            if not selected_indices:
                raise ValueError("No valid pages specified to extract.")

            extracted_page_ids = [page_ids[idx] for idx in selected_indices]
            gen, pages_body = objects[pages_root_id]
            updated_pages_body = self._update_pages_root(pages_body, extracted_page_ids)
            objects[pages_root_id] = (gen, updated_pages_body)

            for pid in extracted_page_ids:
                p_gen, p_body = objects[pid]
                objects[pid] = (p_gen, self._ensure_parent_ref(p_body, pages_root_id))

            kept_set = set(extracted_page_ids)
            for pid in page_ids:
                if pid not in kept_set:
                    objects.pop(pid, None)

            output_bytes = self._serialize_pdf(objects, catalog_id, input_bytes)
            self._verify_output_invariants(
                output_bytes=output_bytes, expected_page_count=len(extracted_page_ids)
            )

            result_meta = {
                "toolId": "extract-pages",
                "pageCount": len(extracted_page_ids),
                "extractedPages": [i + 1 for i in selected_indices],
            }

        else:
            raise NotImplementedError(f"Tool '{tool_id}' not implemented in process_job.")

        # 3. Write to destination file
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(output_bytes)

        result_meta.update(
            {
                "outputSizeBytes": len(output_bytes),
                "engine": self.name,
            }
        )
        logger.info(
            "Successfully processed '%s' on PDF '%s' (output_size=%d bytes)",
            tool_id,
            source_path.name,
            len(output_bytes),
        )
        return result_meta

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
        expected_rotations: list[int] | None = None,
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

        if expected_rotations is not None:
            actual_rotations = inspected["pageRotations"]
            if actual_rotations != expected_rotations:
                raise OutputValidationError(
                    f"Page rotation mismatch in output: expected {expected_rotations}, "
                    f"got {actual_rotations}."
                )

