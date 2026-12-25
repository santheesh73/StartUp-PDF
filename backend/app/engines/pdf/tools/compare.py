"""Compare PDF."""

from pathlib import Path
from typing import Any

from app.engines.pdf.document import InvalidParameters
from app.engines.security.comparison import PdfComparisonEngine


def compare(inputs: list[Path], output: Path, parameters: dict[str, Any]) -> dict[str, Any]:
    if len(inputs) != 2:
        raise InvalidParameters("Compare PDF needs exactly two files.")
    first, second = (path.read_bytes() for path in inputs)
    report = PdfComparisonEngine.compare_documents(first, second)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(PdfComparisonEngine.generate_report_pdf(report, first, second))
    return {
        "overallSimilarityPercent": report.overallSimilarityPercent,
        "doc1PageCount": report.doc1PageCount,
        "doc2PageCount": report.doc2PageCount,
        "identicalPagesCount": report.identicalPagesCount,
        "modifiedPagesCount": report.modifiedPagesCount,
        "addedPagesCount": report.addedPagesCount,
        "removedPagesCount": report.removedPagesCount,
        "summary": report.summary,
    }
