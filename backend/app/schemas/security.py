"""Pydantic v2 Schemas for Digital Signatures, Document Comparison & Security Inspection."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

# ------------------------------------------------------------------------------
# Digital & Visual Signature Schemas
# ------------------------------------------------------------------------------

class VisualSignatureSchema(BaseModel):
    pageNumber: int = Field(default=1, ge=1)
    x: float = Field(default=72.0)
    y: float = Field(default=72.0)
    width: float = Field(default=160.0, gt=0)
    height: float = Field(default=60.0, gt=0)
    signatureType: str = Field(default="drawn", description="'drawn', 'typed', or 'image'")
    signerName: str = Field(default="Authorized Signer", max_length=256)
    imageBase64: str | None = Field(
        default=None, description="Optional Base64-encoded PNG/JPEG signature image"
    )


class DigitalSignatureRequest(BaseModel):
    fileId: UUID
    signerName: str = Field(default="Authorized Signer", max_length=256)
    reason: str = Field(default="Document authenticity and approval", max_length=512)
    location: str = Field(default="Startup-PDF Privacy Engine", max_length=256)
    contactInfo: str | None = Field(default=None, max_length=256)
    certPem: str | None = Field(default=None, description="Optional custom X.509 PEM certificate")
    keyPem: str | None = Field(default=None, description="Optional matching RSA private key PEM")
    keyPassword: str | None = Field(
        default=None, description="Passphrase for encrypted private key"
    )
    visualSignature: VisualSignatureSchema | None = None


class SignatureVerificationItem(BaseModel):
    signatureId: str
    signerName: str
    signingTime: str | None = None
    reason: str | None = None
    location: str | None = None
    isValid: bool
    isTampered: bool
    certExpired: bool
    certSubject: str | None = None
    certIssuer: str | None = None
    byteRange: list[int]
    totalFileSize: int
    hasPostSignatureModifications: bool
    error: str | None = None
    identityVerified: bool = Field(
        default=False, description="Whether a trusted authority vouches for the signer's name"
    )
    isSelfSigned: bool = Field(
        default=False, description="Whether the signer made the certificate"
    )


class SignatureVerificationResponse(BaseModel):
    fileId: UUID
    totalSignatures: int
    signatures: list[SignatureVerificationItem]
    hasValidSignatures: bool
    hasTamperedSignatures: bool
    hasExpiredCertificates: bool


class SignatureResponse(BaseModel):
    outputFileId: UUID
    filename: str
    downloadUrl: str
    signingMode: str  # "visual" or "digital"
    isDigitallySigned: bool
    outputSizeBytes: int


# ------------------------------------------------------------------------------
# Document Comparison Schemas
# ------------------------------------------------------------------------------

class DocumentComparisonRequest(BaseModel):
    doc1FileId: UUID
    doc2FileId: UUID
    doc1Filename: str = Field(default="document_1.pdf")
    doc2Filename: str = Field(default="document_2.pdf")


class TextDiffChunkSchema(BaseModel):
    diffType: str  # "equal", "added", "removed", "modified"
    oldText: str | None = None
    newText: str | None = None
    lineIndex: int


class DimensionDiffSchema(BaseModel):
    hasDimensionChange: bool
    doc1Width: float
    doc1Height: float
    doc2Width: float
    doc2Height: float
    doc1Rotation: int
    doc2Rotation: int
    deltaWidth: float
    deltaHeight: float


class PageComparisonSchema(BaseModel):
    pageNumberDoc1: int | None = None
    pageNumberDoc2: int | None = None
    status: str  # "identical", "modified", "added", "removed"
    similarityPercent: float
    textDifferencesCount: int
    textDiffs: list[TextDiffChunkSchema]
    dimensionDiff: DimensionDiffSchema
    hasImageCountChange: bool
    doc1ImageCount: int
    doc2ImageCount: int


class DocumentComparisonResponse(BaseModel):
    doc1FileId: UUID
    doc2FileId: UUID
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
    pages: list[PageComparisonSchema]
    metadataDiffs: dict[str, dict[str, str | None]]
    summary: str
    reportFileId: UUID
    reportDownloadUrl: str


# ------------------------------------------------------------------------------
# Security Inspection Schemas
# ------------------------------------------------------------------------------

class DecodedPermissionsSchema(BaseModel):
    canPrint: bool
    canModify: bool
    canCopy: bool
    canAnnotate: bool
    canFillForms: bool
    canExtractAccessibility: bool
    canAssemble: bool
    canPrintHighQuality: bool


class ActiveContentIndicatorsSchema(BaseModel):
    hasJavascript: bool
    javascriptActionCount: int
    hasLaunchActions: bool
    launchActionCount: int
    hasEmbeddedFiles: bool
    embeddedFileCount: int
    hasExternalUris: bool
    externalUriCount: int
    externalUris: list[str]
    hasOpenAction: bool


class SecurityRiskIndicatorSchema(BaseModel):
    severity: str  # "high", "medium", "low", "info"
    title: str
    description: str


class DocumentSecurityInspectionResponse(BaseModel):
    fileId: UUID
    isEncrypted: bool
    encryptionAlgorithm: str | None = None
    keyLengthBits: int | None = None
    permissions: DecodedPermissionsSchema
    totalSignatures: int
    signatures: list[SignatureVerificationItem]
    activeContent: ActiveContentIndicatorsSchema
    riskIndicators: list[SecurityRiskIndicatorSchema]
    isSafeVerdict: bool
    summary: str
