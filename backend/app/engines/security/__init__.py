"""Security, Repair, Encryption, Redaction, and OCR Subsystem."""

from app.engines.security.comparison import (
    ComparisonError,
    DimensionDiff,
    DocumentComparisonReport,
    PageComparisonResult,
    PdfComparisonEngine,
    TextDiffChunk,
)
from app.engines.security.crypto import (
    DecryptionResult,
    EncryptionResult,
    PdfSecurityEngine,
    SecurityError,
)
from app.engines.security.inspection import (
    ActiveContentIndicators,
    DecodedPermissions,
    DocumentSecurityReport,
    PdfSecurityInspectionEngine,
    SecurityInspectionError,
    SecurityRiskIndicator,
)
from app.engines.security.ocr import (
    DocumentInspectionResult,
    OcrEngineAdapter,
    OcrResult,
)
from app.engines.security.redaction import (
    PdfRedactionEngine,
    RedactionError,
    RedactionResult,
)
from app.engines.security.repair import (
    PdfRepairEngine,
    RepairError,
    RepairResult,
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
    "PdfRepairEngine",
    "RepairResult",
    "RepairError",
    "PdfSecurityEngine",
    "EncryptionResult",
    "DecryptionResult",
    "SecurityError",
    "PdfRedactionEngine",
    "RedactionResult",
    "RedactionError",
    "OcrEngineAdapter",
    "OcrResult",
    "DocumentInspectionResult",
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
