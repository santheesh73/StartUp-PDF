"""PDF Document Optimization Analysis Service.

Performs deep structural resource accounting:
- File size and page count
- Embedded raster images, resolutions, and aggregate stream sizes
- Font dictionary accounting and embedding metrics
- Content stream compression ratios and uncompressed stream discovery
- Orphan/unreferenced object discovery
- Digital signature conflict identification
- Actionable, grounded recommendations.
"""

import re
import uuid

from app.engines.pdf_utils import (
    extract_objects,
    find_catalog_id,
    resolve_page_ids,
    validate_pdf_header,
)
from app.schemas.optimization import (
    OptimizationAnalysisResponse,
    OptimizationOpportunity,
)


class PdfOptimizationAnalysisEngine:
    """Calculates factual document resource metrics and optimization opportunities."""

    @classmethod
    def analyze(cls, content: bytes) -> OptimizationAnalysisResponse:
        """Inspect and compute optimization metrics for document content."""
        validate_pdf_header(content)
        file_size = len(content)
        objects = extract_objects(content)
        catalog_id = find_catalog_id(objects, content)
        cat_body = objects[catalog_id][1]

        # 1. Page count
        pages_ref_m = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", cat_body)
        pages_id = int(pages_ref_m.group(1)) if pages_ref_m else catalog_id
        page_ids = resolve_page_ids(objects, pages_id)
        page_count = len(page_ids)

        # 2. Streams and image analysis
        stream_count = 0
        uncompressed_streams = 0
        image_count = 0
        estimated_image_bytes = 0
        metadata_bytes = 0

        stream_regex = re.compile(rb"^(<<.*?>>)\s*stream[\r\n]+(.*?)[\r\n]+endstream$", re.DOTALL)

        for _obj_id, (_gen, body) in objects.items():
            match = stream_regex.match(body)
            if match:
                stream_count += 1
                dict_part = match.group(1)
                stream_data = match.group(2)
                stream_len = len(stream_data)

                if b"/Filter" not in dict_part:
                    uncompressed_streams += 1

                if re.search(rb"/Subtype\s*/Image", dict_part):
                    image_count += 1
                    estimated_image_bytes += stream_len

                if re.search(rb"/Type\s*/Metadata", dict_part):
                    metadata_bytes += stream_len

        # 3. Fonts accounting
        font_count = 0
        embedded_font_count = 0
        for _obj_id, (_gen, body) in objects.items():
            is_font = re.search(rb"/Type\s*/Font\b", body)
            is_descriptor = re.search(rb"/Type\s*/FontDescriptor\b", body)
            if is_font and not is_descriptor:
                font_count += 1
            if b"/FontFile" in body or b"/FontFile2" in body or b"/FontFile3" in body:
                embedded_font_count += 1

        # 4. Digital signatures
        sig_matches = list(re.finditer(rb"/Type\s*/Sig\b", content))
        sig_count = len(sig_matches)
        has_signatures = sig_count > 0 or b"/ByteRange" in content

        # 5. Orphan / unreachable objects
        reachable: set[int] = set()
        reachable.add(catalog_id)
        cls._find_reachable(catalog_id, objects, reachable)
        info_m = re.search(rb"/Info\s+(\d+)\s+\d+\s+R", content)
        if info_m:
            info_id = int(info_m.group(1))
            if info_id in objects:
                reachable.add(info_id)
                cls._find_reachable(info_id, objects, reachable)
        orphan_count = max(0, len(objects) - len(reachable))

        # 6. Formulate grounded optimization opportunities
        opportunities: list[OptimizationOpportunity] = []

        if uncompressed_streams > 0:
            est_saved = int(uncompressed_streams * 2048)  # estimated 2KB per stream savings
            opportunities.append(
                OptimizationOpportunity(
                    category="Streams",
                    impact="High" if uncompressed_streams > 2 else "Medium",
                    estimatedSavingsBytes=est_saved,
                    description=(
                        f"Document contains {uncompressed_streams} uncompressed stream(s)."
                    ),
                    recommendation="Apply Flate (zlib) deflate encoding across streams.",
                )
            )

        if image_count > 0 and estimated_image_bytes > 0:
            est_img_savings = max(100, int(estimated_image_bytes * 0.40))  # estimated 40% reduction
            img_kb = max(1, estimated_image_bytes // 1024)
            opportunities.append(
                OptimizationOpportunity(
                    category="Images",
                    impact="High" if estimated_image_bytes > 200000 else "Medium",
                    estimatedSavingsBytes=est_img_savings,
                    description=(
                        f"Detected {image_count} raster image XObject(s) consuming ~{img_kb} KB."
                    ),
                    recommendation=(
                        "Downsample high-DPI images (> 150 DPI) and recompress using DCTDecode."
                    ),
                )
            )

        if orphan_count > 0:
            est_obj_savings = orphan_count * 256
            opportunities.append(
                OptimizationOpportunity(
                    category="Objects",
                    impact="Medium" if orphan_count > 5 else "Low",
                    estimatedSavingsBytes=est_obj_savings,
                    description=(
                        f"Identified {orphan_count} unreferenced indirect object(s) in structure."
                    ),
                    recommendation="Strip orphan objects during document repackaging.",
                )
            )

        if metadata_bytes > 15000:
            opportunities.append(
                OptimizationOpportunity(
                    category="Metadata",
                    impact="Low",
                    estimatedSavingsBytes=metadata_bytes - 2048,
                    description=f"XMP metadata consumes {metadata_bytes // 1024} KB.",
                    recommendation=(
                        "Prune redundant editing histories, thumbnail caches, and piece info."
                    ),
                )
            )

        if has_signatures:
            opportunities.append(
                OptimizationOpportunity(
                    category="Signatures",
                    impact="Notice",
                    estimatedSavingsBytes=0,
                    description=f"Document contains {sig_count} digital signature(s).",
                    recommendation=(
                        "Stream modification or object re-indexing will invalidate signatures. "
                        "Ensure user approval before recompressing."
                    ),
                )
            )

        # High-level summary
        total_potential_savings = sum(o.estimatedSavingsBytes for o in opportunities)
        if total_potential_savings > 10000:
            summary = (
                f"Document can be optimized by an estimated {total_potential_savings // 1024} KB "
                f"({round(total_potential_savings / max(1, file_size) * 100, 1)}% reduction) "
                f"across {len(opportunities)} detected optimization avenues."
            )
        else:
            summary = (
                "Document streams and objects are well-optimized. Minimal byte reduction expected."
            )

        return OptimizationAnalysisResponse(
            fileId=uuid.uuid4(),
            fileSizeBytes=file_size,
            pageCount=page_count,
            imageCount=image_count,
            estimatedImageBytes=estimated_image_bytes,
            fontCount=font_count,
            embeddedFontCount=embedded_font_count,
            streamCount=stream_count,
            uncompressedStreamCount=uncompressed_streams,
            metadataBytes=metadata_bytes,
            orphanObjectCount=orphan_count,
            hasSignatures=has_signatures,
            signatureCount=sig_count,
            opportunities=opportunities,
            summary=summary,
        )

    @classmethod
    def _find_reachable(
        cls,
        current_id: int,
        objects: dict[int, tuple[int, bytes]],
        reachable: set[int],
    ) -> None:
        """Traverse indirect object graph to find all accessible nodes."""
        if current_id not in objects:
            return
        body = objects[current_id][1]
        for ref in re.finditer(rb"(\d+)\s+\d+\s+R\b", body):
            ref_id = int(ref.group(1))
            if ref_id in objects and ref_id not in reachable:
                reachable.add(ref_id)
                cls._find_reachable(ref_id, objects, reachable)
