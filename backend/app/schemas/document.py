"""Pydantic Schemas for Document Intelligence, Forms Inspection & Metadata Endpoints."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentFileRequest(BaseModel):
    fileId: UUID = Field(..., description="Uploaded PDF UUID storage token.")


class PageAnalysisSchema(BaseModel):
    pageNumber: int
    width: float
    height: float
    effectiveWidth: float
    effectiveHeight: float
    rotation: int
    hasExtractableText: bool
    estimatedTextCharacters: int
    estimatedTextLines: int
    imageCount: int
    hasImages: bool
    annotationCount: int
    formFieldCount: int
    appearsScanned: bool
    needsOcr: bool
    analysisMethod: dict[str, str]


class DocumentInspectionResponse(BaseModel):
    fileId: UUID
    pdfVersion: str
    fileSizeBytes: int
    pageCount: int
    isEncrypted: bool
    metadata: dict[str, str | None]
    embeddedFonts: list[str]
    embeddedImageCount: int
    annotationCount: int
    annotationsSummary: list[dict[str, Any]]
    hasAcroForm: bool
    hasXfa: bool
    formFieldCount: int
    hasExtractableText: bool
    scannedPagesCount: int
    needsOcr: bool
    pages: list[PageAnalysisSchema]
    warnings: list[str]


class FormFieldSchema(BaseModel):
    name: str
    fieldType: str
    value: str | bool | None = None
    defaultValue: str | bool | None = None
    readOnly: bool
    required: bool
    multiline: bool
    options: list[str]
    page: int | None = None
    rect: list[float] | None = None
    objectId: int


class FormInspectionResponse(BaseModel):
    fileId: UUID
    hasAcroForm: bool
    hasXfa: bool
    pageCount: int
    fieldCount: int
    fields: list[FormFieldSchema]
    warnings: list[str]


class ValidationCheckSchema(BaseModel):
    name: str
    passed: bool
    message: str


class DocumentValidationResponse(BaseModel):
    fileId: UUID
    isValid: bool
    validationScope: str
    pageCount: int
    fileSizeBytes: int
    isEncrypted: bool
    hasAcroForm: bool
    formFieldCount: int
    annotationCount: int
    checks: list[ValidationCheckSchema]
    errors: list[str]
    warnings: list[str]


class MetadataUpdateRequest(BaseModel):
    fileId: UUID = Field(..., description="Uploaded PDF UUID storage token.")
    title: str | None = Field(default=None, max_length=512)
    author: str | None = Field(default=None, max_length=512)
    subject: str | None = Field(default=None, max_length=1024)
    keywords: str | None = Field(default=None, max_length=1024)


class MetadataUpdateResponse(BaseModel):
    outputFileId: UUID
    filename: str
    downloadUrl: str
    pageCount: int
    previousMetadata: dict[str, str | None]
    updatedMetadata: dict[str, str | None]
