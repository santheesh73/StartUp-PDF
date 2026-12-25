"""Signatures, comparison and security inspection."""

from app.engines.security.comparison import (
    ComparisonError,
    DimensionDiff,
    DocumentComparisonReport,
    PageComparisonResult,
    PdfComparisonEngine,
    TextDiffChunk,
)
from app.engines.security.inspection import (
    ActiveContentIndicators,
    DecodedPermissions,
    DocumentSecurityReport,
    PdfSecurityInspectionEngine,
    SecurityInspectionError,
    SecurityRiskIndicator,
)
from app.engines.security.signatures import (
    DigitalSignatureOptions,
    PdfSignatureEngine,
    SignatureError,
    SignatureInspectionResult,
    SignatureVerificationResult,
    VisualSignatureOptions,
)

__all__ = [
    "PdfSignatureEngine",
    "SignatureError",
    "VisualSignatureOptions",
    "DigitalSignatureOptions",
    "SignatureVerificationResult",
    "SignatureInspectionResult",
    "PdfComparisonEngine",
    "ComparisonError",
    "DocumentComparisonReport",
    "PageComparisonResult",
    "TextDiffChunk",
    "DimensionDiff",
    "PdfSecurityInspectionEngine",
    "SecurityInspectionError",
    "DocumentSecurityReport",
    "DecodedPermissions",
    "ActiveContentIndicators",
    "SecurityRiskIndicator",
]
