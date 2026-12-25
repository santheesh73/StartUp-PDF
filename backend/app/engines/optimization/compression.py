"""Compression for the REST endpoint. The work is done by the Compress PDF tool."""

import tempfile
from pathlib import Path

from app.engines.pdf.tools.compress import compress
from app.schemas.optimization import CompressionParameters, CompressionProfile, CompressionReport


class PdfCompressionEngine:
    @classmethod
    def compress(
        cls, content: bytes, parameters: CompressionParameters | None = None
    ) -> tuple[bytes, CompressionReport]:
        options = parameters or CompressionParameters()
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "in.pdf", Path(folder) / "out.pdf"
            source.write_bytes(content)
            result = compress([source], output, options.model_dump(mode="json"))
            data = output.read_bytes()
        warnings = [w for w in result["warnings"] if "signature" not in w]
        if options.profile is CompressionProfile.MAXIMUM and result["reduced"]:
            warnings.append("Images have a lower visual quality. Look at the result first.")
        return data, CompressionReport(
            originalSizeBytes=result["originalSizeBytes"],
            optimizedSizeBytes=result["optimizedSizeBytes"],
            bytesSaved=result["bytesSaved"],
            percentChange=result["percentChange"],
            compressionProfile=result["profile"],
            operationsApplied=result["operationsApplied"],
            qualityWarnings=warnings,
            hasSignatures=result["hasSignatures"],
            signatureWarning=(
                "Compressing the file invalidates its digital signature."
                if result["hasSignatures"] and result["reduced"] else None
            ),
            isValidated=True,
        )
