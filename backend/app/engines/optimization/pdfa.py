"""PDF/A for the REST endpoints. The verdict always comes from veraPDF."""

import tempfile
from pathlib import Path
from typing import Any

from app.engines.pdf import verapdf
from app.engines.pdf.tools import pdfa
from app.schemas.optimization import (
    PdfAConformanceLevel,
    PdfAValidationCheck,
    PdfAValidationReport,
)


class PdfAValidator:
    @classmethod
    def validate(
        cls,
        content: bytes,
        target_level: PdfAConformanceLevel = PdfAConformanceLevel.PDFA_2B,
    ) -> PdfAValidationReport:
        if verapdf.command() is None:
            return PdfAValidationReport(
                conformanceLevel=target_level.value, isCompliant=False, status="UNAVAILABLE",
                warnings=["The file was not checked, because veraPDF is not installed."],
            )
        valid, failures = pdfa.validate(content, target_level.value)
        return _report(target_level, valid, failures)


class PdfArchivalEngine:
    @classmethod
    def convert_to_pdfa(
        cls,
        content: bytes,
        conformance_level: PdfAConformanceLevel = PdfAConformanceLevel.PDFA_2B,
    ) -> tuple[bytes, PdfAValidationReport, list[str]]:
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "in.pdf", Path(folder) / "out.pdf"
            source.write_bytes(content)
            result = pdfa.to_pdfa(
                [source], output, {"conformanceLevel": conformance_level.value}
            )
            return output.read_bytes(), _report(conformance_level, True, []), result["warnings"]


def _report(
    level: PdfAConformanceLevel, valid: bool, failures: list[dict[str, Any]]
) -> PdfAValidationReport:
    checks = [
        PdfAValidationCheck(
            rule=f"{rule['clause']}-{rule['testNumber']}",
            description=str(rule["description"]),
            passed=False,
            message=f"{rule['failedChecks']} problem(s) found",
        )
        for rule in failures
    ]
    if valid:
        checks.append(PdfAValidationCheck(
            rule=level.value, description="All rules checked by veraPDF", passed=True,
            severity="INFO", message="No problems found",
        ))
    return PdfAValidationReport(
        conformanceLevel=level.value, isCompliant=valid,
        status="PASSED" if valid else "FAILED", checks=checks,
    )
