"""What takes space in a PDF, measured by compressing a copy of it."""

from uuid import UUID

import pikepdf
from pikepdf import Dictionary, Name

from app.engines.optimization.compression import PdfCompressionEngine
from app.engines.pdf.document import open_document
from app.engines.security.signatures import PdfSignatureEngine
from app.schemas.optimization import OptimizationAnalysisResponse, OptimizationOpportunity

FONT_FILES = ("/FontFile", "/FontFile2", "/FontFile3")


class PdfOptimizationAnalysisEngine:
    @classmethod
    def analyze(cls, content: bytes) -> OptimizationAnalysisResponse:
        images = image_bytes = fonts = embedded = streams = plain = metadata = 0
        with open_document(content) as pdf:
            reachable = _reachable(pdf)
            present = 0
            for item in pdf.objects:
                present += 1
                if isinstance(item, pikepdf.Stream):
                    size = len(item.read_raw_bytes())
                    streams += 1
                    plain += "/Filter" not in item
                    if item.get("/Subtype") == Name.Image:
                        images += 1
                        image_bytes += size
                    if item.get("/Type") == Name.Metadata:
                        metadata += size
                elif isinstance(item, Dictionary) and item.get("/Type") == Name.Font:
                    fonts += "/DescendantFonts" not in item
                    details = item.get("/FontDescriptor")
                    embedded += isinstance(details, Dictionary) and any(
                        key in details for key in FONT_FILES
                    )
            pages = len(pdf.pages)
            unused = max(0, present - reachable)
        signatures = PdfSignatureEngine.verify_signatures(content).totalSignatures
        _, report = PdfCompressionEngine.compress(content)
        saved = max(0, report.bytesSaved)

        opportunities = []
        if saved:
            share = saved / len(content)
            opportunities.append(OptimizationOpportunity(
                category="Images" if image_bytes > len(content) / 2 else "Streams",
                impact="High" if share > 0.4 else "Medium" if share > 0.1 else "Low",
                estimatedSavingsBytes=saved,
                description=f"The file can become about {share:.0%} smaller.",
                recommendation="Use Compress PDF with the recommended profile.",
            ))
        if signatures:
            opportunities.append(OptimizationOpportunity(
                category="Signatures", impact="Notice", estimatedSavingsBytes=0,
                description=f"The document has {signatures} digital signature(s).",
                recommendation="Any change, also compression, makes digital signatures invalid.",
            ))
        return OptimizationAnalysisResponse(
            fileId=UUID(int=0),
            fileSizeBytes=len(content),
            pageCount=pages,
            imageCount=images,
            estimatedImageBytes=image_bytes,
            fontCount=fonts,
            embeddedFontCount=embedded,
            streamCount=streams,
            uncompressedStreamCount=plain,
            metadataBytes=metadata,
            orphanObjectCount=unused,
            hasSignatures=signatures > 0,
            signatureCount=signatures,
            opportunities=opportunities,
            summary=(
                f"The recommended profile makes this file {saved:,} bytes smaller."
                if saved else "This file is already small. Compressing it gains nothing."
            ),
        )


def _reachable(pdf: pikepdf.Pdf) -> int:
    seen: set[tuple[int, int]] = set()
    waiting = [pdf.trailer]
    while waiting:
        item = waiting.pop()
        if isinstance(item, pikepdf.Object) and item.is_indirect:
            if item.objgen in seen:
                continue
            seen.add(item.objgen)
        if isinstance(item, (Dictionary, pikepdf.Stream)):
            waiting += [v for v in item.values() if isinstance(v, pikepdf.Object)]
        elif isinstance(item, pikepdf.Array):
            waiting += [v for v in item if isinstance(v, pikepdf.Object)]
    return len(seen)
