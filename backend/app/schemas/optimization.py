"""Pydantic schemas for Phase 13 PDF Optimization, Accessibility & Archiving."""

from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# ------------------------------------------------------------------------------
# PDF Compression
# ------------------------------------------------------------------------------


class CompressionProfile(StrEnum):
    RECOMMENDED = "recommended"
    HIGH_QUALITY = "high_quality"
    MAXIMUM = "maximum"
    CUSTOM = "custom"


class CompressionParameters(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    profile: CompressionProfile = Field(
        default=CompressionProfile.RECOMMENDED,
        description="Preset compression profile",
    )
    compressionLevel: int = Field(
        default=9,
        ge=1,
        le=9,
        description="Zlib stream compression level (1-9)",
    )
    downsampleImages: bool = Field(
        default=True,
        description="Whether to downsample raster images",
    )
    imageQuality: int = Field(
        default=75,
        ge=10,
        le=100,
        description="Target JPEG/raster quality (10-100)",
    )
    targetDpi: int = Field(
        default=150,
        ge=72,
        le=300,
        description="Target DPI for image downsampling",
    )
    stripMetadata: bool = Field(
        default=False,
        description="Whether to strip non-essential document metadata",
    )
    removeUnusedObjects: bool = Field(
        default=True,
        description="Whether to remove unreferenced/orphan objects",
    )


class CompressionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fileId: UUID = Field(..., description="File UUID to compress")
    parameters: CompressionParameters = Field(
        default_factory=CompressionParameters,
        description="Compression options and parameters",
    )


class CompressionReport(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    originalSizeBytes: int = Field(..., description="Original file size in bytes")
    optimizedSizeBytes: int = Field(..., description="Optimized file size in bytes")
    bytesSaved: int = Field(
        ..., description="Actual size reduction in bytes (can be 0 or negative)"
    )
    percentChange: float = Field(
        ..., description="Percentage size change (negative indicates reduction)"
    )
    compressionProfile: str = Field(..., description="Profile applied to the document")
    operationsApplied: list[str] = Field(
        default_factory=list, description="List of optimization steps executed"
    )
    qualityWarnings: list[str] = Field(
        default_factory=list, description="Quality preservation warnings"
    )
    hasSignatures: bool = Field(
        default=False, description="Whether document contains digital signatures"
    )
    signatureWarning: str | None = Field(
        default=None, description="Warning if optimization breaks signatures"
    )
    isValidated: bool = Field(
        default=True, description="Whether output passed structural re-parse validation"
    )


class CompressionResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    outputFileId: UUID = Field(..., description="Stored optimized PDF artifact UUID")
    filename: str = Field(..., description="Output file name")
    report: CompressionReport = Field(
        ..., description="Comprehensive compression and quality metrics"
    )


# ------------------------------------------------------------------------------
# PDF/A Archival Conversion & Validation
# ------------------------------------------------------------------------------


class PdfAConformanceLevel(StrEnum):
    PDFA_1B = "PDF/A-1b"
    PDFA_2B = "PDF/A-2b"
    PDFA_3B = "PDF/A-3b"


class PdfAConversionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fileId: UUID = Field(..., description="File UUID to convert to PDF/A")
    conformanceLevel: PdfAConformanceLevel = Field(
        default=PdfAConformanceLevel.PDFA_1B,
        description="Target ISO 19005 archival conformance profile",
    )


class PdfAValidationCheck(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    rule: str = Field(..., description="ISO 19005 standard clause or rule identifier")
    description: str = Field(..., description="Human-readable rule description")
    passed: bool = Field(..., description="Whether document satisfies the clause")
    severity: str = Field(
        default="ERROR", description="Severity if check fails: ERROR, WARNING, INFO"
    )
    message: str = Field(..., description="Diagnostic explanation or finding")


class PdfAValidationReport(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    conformanceLevel: str = Field(..., description="Target or inspected conformance level")
    isCompliant: bool = Field(..., description="True only if all mandatory rules pass")
    status: str = Field(..., description="PASSED, FAILED, or UNAVAILABLE")
    checks: list[PdfAValidationCheck] = Field(
        default_factory=list, description="Rule-by-rule audit checks"
    )
    warnings: list[str] = Field(default_factory=list, description="Non-fatal warnings")
    unsupportedFeatures: list[str] = Field(
        default_factory=list, description="Features stripped or unsupported"
    )


class PdfAConversionResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    outputFileId: UUID = Field(..., description="Stored PDF/A artifact UUID")
    filename: str = Field(..., description="Output file name")
    conformanceLevel: str = Field(..., description="Target conformance profile")
    validation: PdfAValidationReport = Field(..., description="Conformance validation results")
    warnings: list[str] = Field(default_factory=list, description="Sanitization warnings")


class PdfAValidationRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fileId: UUID = Field(..., description="File UUID to validate against ISO 19005")
    conformanceLevel: PdfAConformanceLevel = Field(
        default=PdfAConformanceLevel.PDFA_1B,
        description="Target conformance level to validate against",
    )


# ------------------------------------------------------------------------------
# PDF Accessibility Inspection & Remediation
# ------------------------------------------------------------------------------


class AccessibilityFindingSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    NOT_EVALUATED = "not_evaluated"


class AccessibilityFinding(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., description="Finding identifier")
    category: str = Field(
        ...,
        description="Structure, Metadata, AlternativeText, Forms, ReadingOrder, Tables, Language",
    )
    severity: AccessibilityFindingSeverity = Field(..., description="Severity classification")
    message: str = Field(..., description="Finding description")
    pageNumber: int | None = Field(default=None, description="Page number if localized")
    remediation: str = Field(..., description="Recommended remediation action")


class AccessibilityInspectionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fileId: UUID = Field(..., description="File UUID to inspect for accessibility")


class AccessibilityInspectionResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fileId: UUID = Field(..., description="Inspected file UUID")
    isTagged: bool = Field(
        ..., description="Whether document is Tagged PDF (/Marked true and /StructTreeRoot)"
    )
    hasTitle: bool = Field(
        ..., description="Whether document has non-empty Title in /Info or XMP"
    )
    title: str | None = Field(default=None, description="Extracted document title")
    hasLanguage: bool = Field(..., description="Whether document has /Lang identifier")
    language: str | None = Field(default=None, description="Extracted natural language code")
    headingCount: int = Field(default=0, description="Detected structural headings (H1-H6)")
    imageCount: int = Field(default=0, description="Total embedded image XObjects")
    imagesWithAltText: int = Field(default=0, description="Images with /Alt description")
    formFieldCount: int = Field(default=0, description="Total interactive form fields")
    formFieldsWithLabels: int = Field(
        default=0, description="Form fields with accessible /TU tooltips"
    )
    hasLogicalStructure: bool = Field(
        ..., description="Whether document contains logical structure tree"
    )
    overallScore: int = Field(..., ge=0, le=100, description="Accessibility score (0-100)")
    complianceEstimate: str = Field(
        ..., description="Non-compliant, Partially compliant, Substantially compliant"
    )
    findings: list[AccessibilityFinding] = Field(
        default_factory=list, description="Categorized audit findings"
    )
    disclaimer: str = Field(
        default="Heuristic inspection; does not constitute certified legal WCAG/PDF/UA compliance.",
        description="Legal disclaimer regarding heuristic evaluation",
    )


class AccessibilityRemediationRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fileId: UUID = Field(..., description="File UUID to remediate")
    title: str | None = Field(default=None, description="Document title to set in /Info and XMP")
    language: str | None = Field(
        default=None,
        description="BCP 47 language code to set in Catalog /Lang (e.g., 'en-US')",
    )
    formFieldLabels: dict[str, str] | None = Field(
        default=None,
        description="Mapping of form field name to accessible tooltip /TU label",
    )
    imageAltTexts: dict[str, str] | None = Field(
        default=None,
        description="Mapping of image name or object ID to /Alt text description",
    )


class AccessibilityRemediationResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    outputFileId: UUID = Field(..., description="Stored remediated PDF artifact UUID")
    filename: str = Field(..., description="Remediated file name")
    appliedRemediations: list[str] = Field(
        default_factory=list, description="List of remediation actions taken"
    )
    updatedProperties: dict[str, Any] = Field(
        default_factory=dict, description="Summary of updated properties"
    )


# ------------------------------------------------------------------------------
# PDF Optimization Analysis
# ------------------------------------------------------------------------------


class OptimizationOpportunity(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    category: str = Field(
        ..., description="Images, Streams, Fonts, Objects, Signatures, Metadata"
    )
    impact: str = Field(..., description="High, Medium, Low, or Notice")
    estimatedSavingsBytes: int = Field(..., description="Estimated potential byte savings")
    description: str = Field(..., description="Description of the optimization opportunity")
    recommendation: str = Field(..., description="Actionable recommendation")


class OptimizationAnalysisRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fileId: UUID = Field(..., description="File UUID to analyze for optimization")


class OptimizationAnalysisResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    fileId: UUID = Field(..., description="Analyzed file UUID")
    fileSizeBytes: int = Field(..., description="Total file size in bytes")
    pageCount: int = Field(..., description="Number of pages")
    imageCount: int = Field(..., description="Total image XObjects detected")
    estimatedImageBytes: int = Field(
        ..., description="Estimated aggregate byte size of image streams"
    )
    fontCount: int = Field(..., description="Total font dictionaries")
    embeddedFontCount: int = Field(..., description="Number of fully or subset-embedded fonts")
    streamCount: int = Field(..., description="Total indirect stream objects")
    uncompressedStreamCount: int = Field(
        ..., description="Number of streams without /Filter or compression"
    )
    metadataBytes: int = Field(
        ..., description="Estimated bytes consumed by metadata and XML streams"
    )
    orphanObjectCount: int = Field(..., description="Number of unreferenced indirect objects")
    hasSignatures: bool = Field(..., description="Whether document has digital signatures")
    signatureCount: int = Field(default=0, description="Number of digital signatures detected")
    opportunities: list[OptimizationOpportunity] = Field(
        default_factory=list,
        description="Actionable, grounded optimization opportunities",
    )
    summary: str = Field(..., description="High-level assessment summary")
