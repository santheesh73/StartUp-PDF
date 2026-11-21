"""ISO 32000-1 Document Revision Comparison & Difference Analysis Engine.

Performs:
1. Structural document comparison (page counts, dimensions, rotations, metadata).
2. Per-page normalized text comparison and line-by-line delta extraction via SequenceMatcher.
3. Visual layout difference detection (dimension deltas, orientation shifts, image count changes).
4. Downloadable structured comparison reports and executive difference summaries.
"""

from __future__ import annotations

import difflib
import logging
import re
from dataclasses import dataclass

from app.engines.conversion.pdf_extractor import (
    decompress_flate_stream,
    extract_all_text_from_pdf,
    parse_text_from_stream,
)
from app.engines.intelligence.inspector import PdfDocumentInspectionService
from app.engines.pdf_utils import (
    extract_objects,
    extract_ref,
    extract_refs_array,
    find_catalog_id,
    resolve_page_ids,
    serialize_pdf,
    strip_dict_stream,
)

logger = logging.getLogger("startup_pdf.comparison")


class ComparisonError(Exception):
    """Raised when PDF comparison fails or documents are unparseable."""
    pass


@dataclass
class TextDiffChunk:
    diffType: str  # "equal", "added", "removed", "modified"
    oldText: str | None
    newText: str | None
    lineIndex: int


@dataclass
class DimensionDiff:
    hasDimensionChange: bool
    doc1Width: float
    doc1Height: float
    doc2Width: float
    doc2Height: float
    doc1Rotation: int
    doc2Rotation: int
    deltaWidth: float
    deltaHeight: float


@dataclass
class PageComparisonResult:
    pageNumberDoc1: int | None
    pageNumberDoc2: int | None
    status: str  # "identical", "modified", "added", "removed"
    similarityPercent: float
    textDifferencesCount: int
    textDiffs: list[TextDiffChunk]
    dimensionDiff: DimensionDiff
    hasImageCountChange: bool
    doc1ImageCount: int
    doc2ImageCount: int


@dataclass
class DocumentComparisonReport:
    doc1Filename: str
    doc2Filename: str
    doc1PageCount: int
    doc2PageCount: int
    doc1SizeBytes: int
    doc2SizeBytes: int
    identicalPagesCount: int
    modifiedPagesCount: int
    addedPagesCount: int
    removedPagesCount: int
    overallSimilarityPercent: float
    pages: list[PageComparisonResult]
    metadataDiffs: dict[str, dict[str, str | None]]
    summary: str


class PdfComparisonEngine:
    """Production Dual-Document Difference and Similarity Inspection Engine."""

    @staticmethod
    def compare_documents(
        doc1_bytes: bytes,
        doc2_bytes: bytes,
        doc1_filename: str = "document_1.pdf",
        doc2_filename: str = "document_2.pdf",
    ) -> DocumentComparisonReport:
        """Compare two PDF documents across structure, extractable text, and layout geometry."""
        try:
            inspect1 = PdfDocumentInspectionService.inspect(doc1_bytes)
            inspect2 = PdfDocumentInspectionService.inspect(doc2_bytes)
        except Exception as err:
            msg = f"Failed to inspect input documents for comparison: {err}"
            raise ComparisonError(msg) from err

        page_count_1 = inspect1.pageCount
        page_count_2 = inspect2.pageCount

        # 1. Compare Document Metadata
        metadata_diffs: dict[str, dict[str, str | None]] = {}
        all_meta_keys = set(inspect1.metadata.keys()) | set(inspect2.metadata.keys())
        for key in sorted(all_meta_keys):
            val1 = inspect1.metadata.get(key)
            val2 = inspect2.metadata.get(key)
            if val1 != val2:
                metadata_diffs[key] = {"doc1": val1, "doc2": val2}

        # 2. Page-by-Page Comparison
        max_pages = max(page_count_1, page_count_2)
        pages_results: list[PageComparisonResult] = []

        identical_count = 0
        modified_count = 0
        added_count = 0
        removed_count = 0
        similarity_accumulator = 0.0

        for idx in range(max_pages):
            p1_num = idx + 1 if idx < page_count_1 else None
            p2_num = idx + 1 if idx < page_count_2 else None

            # Case A: Page removed in Document 2
            if p2_num is None:
                p1_info = inspect1.pages[idx]
                pages_results.append(PageComparisonResult(
                    pageNumberDoc1=p1_num,
                    pageNumberDoc2=None,
                    status="removed",
                    similarityPercent=0.0,
                    textDifferencesCount=p1_info.estimatedTextLines,
                    textDiffs=[TextDiffChunk("removed", f"(Page {p1_num} was removed)", None, 1)],
                    dimensionDiff=DimensionDiff(
                        hasDimensionChange=True,
                        doc1Width=p1_info.width,
                        doc1Height=p1_info.height,
                        doc2Width=0.0,
                        doc2Height=0.0,
                        doc1Rotation=p1_info.rotation,
                        doc2Rotation=0,
                        deltaWidth=-p1_info.width,
                        deltaHeight=-p1_info.height,
                    ),
                    hasImageCountChange=p1_info.imageCount > 0,
                    doc1ImageCount=p1_info.imageCount,
                    doc2ImageCount=0,
                ))
                removed_count += 1
                continue

            # Case B: Page added in Document 2
            if p1_num is None:
                p2_info = inspect2.pages[idx]
                pages_results.append(PageComparisonResult(
                    pageNumberDoc1=None,
                    pageNumberDoc2=p2_num,
                    status="added",
                    similarityPercent=0.0,
                    textDifferencesCount=p2_info.estimatedTextLines,
                    textDiffs=[TextDiffChunk("added", None, f"(Page {p2_num} was newly added)", 1)],
                    dimensionDiff=DimensionDiff(
                        hasDimensionChange=True,
                        doc1Width=0.0,
                        doc1Height=0.0,
                        doc2Width=p2_info.width,
                        doc2Height=p2_info.height,
                        doc1Rotation=0,
                        doc2Rotation=p2_info.rotation,
                        deltaWidth=p2_info.width,
                        deltaHeight=p2_info.height,
                    ),
                    hasImageCountChange=p2_info.imageCount > 0,
                    doc1ImageCount=0,
                    doc2ImageCount=p2_info.imageCount,
                ))
                added_count += 1
                continue

            # Case C: Page exists in both documents
            p1_info = inspect1.pages[idx]
            p2_info = inspect2.pages[idx]

            # Extract text per page
            text1 = PdfComparisonEngine._extract_page_text(doc1_bytes, idx + 1)
            text2 = PdfComparisonEngine._extract_page_text(doc2_bytes, idx + 1)

            lines1 = [line.strip() for line in text1.splitlines() if line.strip()]
            lines2 = [line.strip() for line in text2.splitlines() if line.strip()]

            matcher = difflib.SequenceMatcher(None, lines1, lines2)
            similarity = round(matcher.ratio() * 100.0, 1)

            diff_chunks: list[TextDiffChunk] = []
            diffs_count = 0
            line_cursor = 1

            for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                if tag == "equal":
                    for line in lines1[i1:i2]:
                        diff_chunks.append(TextDiffChunk("equal", line, line, line_cursor))
                        line_cursor += 1
                elif tag == "replace":
                    diffs_count += max(i2 - i1, j2 - j1)
                    old_sub = "\n".join(lines1[i1:i2])
                    new_sub = "\n".join(lines2[j1:j2])
                    diff_chunks.append(TextDiffChunk("modified", old_sub, new_sub, line_cursor))
                    line_cursor += 1
                elif tag == "delete":
                    diffs_count += (i2 - i1)
                    for line in lines1[i1:i2]:
                        diff_chunks.append(TextDiffChunk("removed", line, None, line_cursor))
                        line_cursor += 1
                elif tag == "insert":
                    diffs_count += (j2 - j1)
                    for line in lines2[j1:j2]:
                        diff_chunks.append(TextDiffChunk("added", None, line, line_cursor))
                        line_cursor += 1

            # Dimension comparison
            delta_w = round(p2_info.width - p1_info.width, 2)
            delta_h = round(p2_info.height - p1_info.height, 2)
            has_dim_change = (
                abs(delta_w) > 0.5
                or abs(delta_h) > 0.5
                or p1_info.rotation != p2_info.rotation
            )

            dim_diff = DimensionDiff(
                hasDimensionChange=has_dim_change,
                doc1Width=p1_info.width,
                doc1Height=p1_info.height,
                doc2Width=p2_info.width,
                doc2Height=p2_info.height,
                doc1Rotation=p1_info.rotation,
                doc2Rotation=p2_info.rotation,
                deltaWidth=delta_w,
                deltaHeight=delta_h,
            )

            img_change = p1_info.imageCount != p2_info.imageCount
            is_identical = (similarity >= 99.9 and not has_dim_change and not img_change)

            if is_identical:
                status = "identical"
                identical_count += 1
            else:
                status = "modified"
                modified_count += 1

            similarity_accumulator += similarity

            pages_results.append(PageComparisonResult(
                pageNumberDoc1=p1_num,
                pageNumberDoc2=p2_num,
                status=status,
                similarityPercent=similarity,
                textDifferencesCount=diffs_count,
                textDiffs=diff_chunks,
                dimensionDiff=dim_diff,
                hasImageCountChange=img_change,
                doc1ImageCount=p1_info.imageCount,
                doc2ImageCount=p2_info.imageCount,
            ))

        overall_sim = round(similarity_accumulator / max_pages, 1) if max_pages > 0 else 100.0

        # Construct concise summary narrative
        summary_parts = []
        if identical_count == max_pages:
            summary = "Both documents are identical in structure and extractable text content."
        else:
            if modified_count > 0:
                summary_parts.append(f"{modified_count} page(s) modified")
            if added_count > 0:
                summary_parts.append(f"{added_count} page(s) added")
            if removed_count > 0:
                summary_parts.append(f"{removed_count} page(s) removed")
            if identical_count > 0:
                summary_parts.append(f"{identical_count} page(s) unchanged")
            parts_str = ", ".join(summary_parts)
            summary = f"Comparison complete: {overall_sim}% overall similarity ({parts_str})."

        return DocumentComparisonReport(
            doc1Filename=doc1_filename,
            doc2Filename=doc2_filename,
            doc1PageCount=page_count_1,
            doc2PageCount=page_count_2,
            doc1SizeBytes=len(doc1_bytes),
            doc2SizeBytes=len(doc2_bytes),
            identicalPagesCount=identical_count,
            modifiedPagesCount=modified_count,
            addedPagesCount=added_count,
            removedPagesCount=removed_count,
            overallSimilarityPercent=overall_sim,
            pages=pages_results,
            metadataDiffs=metadata_diffs,
            summary=summary,
        )

    @staticmethod
    def _extract_page_text(pdf_bytes: bytes, page_number: int) -> str:
        """Extract extractable text tokens from a specific page."""
        try:
            objects = extract_objects(pdf_bytes)
            cat_id = find_catalog_id(objects, pdf_bytes)
            catalog_body = objects[cat_id][1]
            pages_root_id = extract_ref(catalog_body, "Pages")
            if pages_root_id is None or pages_root_id not in objects:
                return ""
            page_ids = resolve_page_ids(objects, pages_root_id)
            if not page_ids:
                page_ids = [
                    oid
                    for oid, (_, b) in objects.items()
                    if re.search(rb"/Type\s*/Page\b", b) and not re.search(rb"/Type\s*/Pages\b", b)
                ]
            if page_number < 1 or page_number > len(page_ids):
                return ""
            pid = page_ids[page_number - 1]
            pbody = objects[pid][1]

            c_refs: list[int] = []
            single_ref = extract_ref(pbody, "Contents")
            if single_ref is not None:
                c_refs.append(single_ref)
            else:
                c_refs.extend(extract_refs_array(pbody, "Contents"))

            lines: list[str] = []
            for cid in c_refs:
                if cid in objects:
                    _, c_raw = strip_dict_stream(objects[cid][1])
                    if c_raw:
                        decoded_stream = decompress_flate_stream(c_raw)
                        parsed_lines = parse_text_from_stream(decoded_stream)
                        for txt, _ in parsed_lines:
                            clean = str(txt).strip()
                            if clean:
                                lines.append(clean)
            if lines:
                return "\n".join(lines)

            # Fallback for single page documents
            if len(page_ids) == 1:
                all_lines = extract_all_text_from_pdf(pdf_bytes)
                return "\n".join(all_lines)
            return ""
        except Exception:
            return ""

    @staticmethod
    def generate_report_pdf(report: DocumentComparisonReport) -> bytes:
        """Generate a clean, printable ISO 32000-1 comparison report document."""
        objects: dict[int, tuple[int, bytes]] = {}

        # 1. Info dictionary
        title_str = f"Comparison Report: {report.doc1Filename} vs {report.doc2Filename}"
        objects[1] = (
            0,
            (
                f"<< /Title ({title_str}) "
                f"/Author (Startup-PDF Engine) /Creator (StartupPdfComparisonService) >>"
            ).encode("ascii"),
        )

        # 2. Pages root
        objects[2] = (
            0,
            b"<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>",
        )

        # Stream content
        d1_info = f" ({report.doc1PageCount} pages, {report.doc1SizeBytes} bytes)"
        d2_info = f" ({report.doc2PageCount} pages, {report.doc2SizeBytes} bytes)"
        stream_lines = [
            "BT",
            "/F1 18 Tf",
            "50 740 Td (PDF Comparison Report) Tj",
            "/F1 11 Tf",
            "0 -24 Td (Original Document: " + report.doc1Filename + d1_info + ") Tj",
            "0 -18 Td (Comparison Document: " + report.doc2Filename + d2_info + ") Tj",
            "0 -18 Td (Overall Similarity Score: " + f"{report.overallSimilarityPercent}%) Tj",
            "0 -18 Td (Summary: " + report.summary + ") Tj",
            "/F1 13 Tf",
            "0 -28 Td (Page-by-Page Audit Summary) Tj",
            "/F1 10 Tf",
        ]

        curr_y = 616
        for p in report.pages[:15]:
            p1_str = str(p.pageNumberDoc1) if p.pageNumberDoc1 else "-"
            p2_str = str(p.pageNumberDoc2) if p.pageNumberDoc2 else "-"
            status_str = p.status.upper()
            line_str = (
                f"Page {p1_str} -> {p2_str} | Status: {status_str} | "
                f"Similarity: {p.similarityPercent}% | Diffs: {p.textDifferencesCount}"
            )
            stream_lines.extend(["0 -16 Td (" + line_str + ") Tj"])
            curr_y -= 16

        stream_lines.append("ET")
        stream_body = "\n".join(stream_lines).encode("latin-1", errors="replace")

        # 4. Content stream
        objects[4] = (
            0,
            f"<< /Length {len(stream_body)} >>\nstream\n".encode("ascii")
            + stream_body
            + b"\nendstream",
        )

        # 3. Page object
        page_dict = (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 612 792 ] "
            b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>"
        )
        objects[3] = (
            0,
            page_dict,
        )

        # 5. Font
        objects[5] = (
            0,
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        )

        return serialize_pdf(objects, catalog_id=2, info_id=1)
