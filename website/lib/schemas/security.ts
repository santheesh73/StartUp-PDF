import { z } from "zod";

// ==============================================================================
// Feature A: Sign PDF Schemas
// ==============================================================================

export const VisualSignatureSchema = z.object({
  pageNumber: z.number().int().positive().default(1),
  x: z.number().default(72.0),
  y: z.number().default(72.0),
  width: z.number().positive().default(160.0),
  height: z.number().positive().default(60.0),
  signatureType: z.enum(["drawn", "typed", "image"]).default("drawn"),
  signerName: z.string().max(256).default("Authorized Signer"),
  imageBase64: z.string().nullable().optional(),
});

export type VisualSignature = z.infer<typeof VisualSignatureSchema>;

export const DigitalSignatureRequestSchema = z.object({
  fileId: z.guid(),
  signerName: z.string().max(256).default("Authorized Signer"),
  reason: z.string().max(512).default("Document authenticity and approval"),
  location: z.string().max(256).default("Startup-PDF Privacy Engine"),
  contactInfo: z.string().max(256).nullable().optional(),
  certPem: z.string().nullable().optional(),
  keyPem: z.string().nullable().optional(),
  keyPassword: z.string().nullable().optional(),
  visualSignature: VisualSignatureSchema.nullable().optional(),
});

export type DigitalSignatureRequest = z.infer<typeof DigitalSignatureRequestSchema>;
export type DigitalSignatureRequestInput = z.input<typeof DigitalSignatureRequestSchema>;

export const SignatureVerificationItemSchema = z.object({
  signatureId: z.string(),
  signerName: z.string(),
  signingTime: z.string().nullable().optional(),
  reason: z.string().nullable().optional(),
  location: z.string().nullable().optional(),
  isValid: z.boolean(),
  isTampered: z.boolean(),
  certExpired: z.boolean(),
  identityVerified: z.boolean().default(false),
  certSubject: z.string().nullable().optional(),
  certIssuer: z.string().nullable().optional(),
  byteRange: z.array(z.number().int()),
  totalFileSize: z.number().int(),
  hasPostSignatureModifications: z.boolean(),
  error: z.string().nullable().optional(),
});

export type SignatureVerificationItem = z.infer<typeof SignatureVerificationItemSchema>;

export const SignatureVerificationResponseSchema = z.object({
  fileId: z.guid(),
  totalSignatures: z.number().int().nonnegative(),
  signatures: z.array(SignatureVerificationItemSchema),
  hasValidSignatures: z.boolean(),
  hasTamperedSignatures: z.boolean(),
  hasExpiredCertificates: z.boolean(),
});

export type SignatureVerificationResponse = z.infer<typeof SignatureVerificationResponseSchema>;

export const SignatureResponseSchema = z.object({
  outputFileId: z.guid(),
  filename: z.string(),
  downloadUrl: z.string(),
  signingMode: z.enum(["visual", "digital"]),
  isDigitallySigned: z.boolean(),
  outputSizeBytes: z.number().int().positive(),
});

export type SignatureResponse = z.infer<typeof SignatureResponseSchema>;

// ==============================================================================
// Feature B: Compare PDF Schemas
// ==============================================================================

export const TextDiffChunkSchema = z.object({
  diffType: z.enum(["equal", "added", "removed", "modified"]),
  oldText: z.string().nullable().optional(),
  newText: z.string().nullable().optional(),
  lineIndex: z.number().int(),
});

export type TextDiffChunk = z.infer<typeof TextDiffChunkSchema>;

export const DimensionDiffSchema = z.object({
  hasDimensionChange: z.boolean(),
  doc1Width: z.number(),
  doc1Height: z.number(),
  doc2Width: z.number(),
  doc2Height: z.number(),
  doc1Rotation: z.number().int(),
  doc2Rotation: z.number().int(),
  deltaWidth: z.number(),
  deltaHeight: z.number(),
});

export type DimensionDiff = z.infer<typeof DimensionDiffSchema>;

export const PageComparisonSchema = z.object({
  pageNumberDoc1: z.number().int().nullable().optional(),
  pageNumberDoc2: z.number().int().nullable().optional(),
  status: z.enum(["identical", "modified", "added", "removed"]),
  similarityPercent: z.number(),
  textDifferencesCount: z.number().int().nonnegative(),
  textDiffs: z.array(TextDiffChunkSchema),
  dimensionDiff: DimensionDiffSchema,
  hasImageCountChange: z.boolean(),
  doc1ImageCount: z.number().int().nonnegative(),
  doc2ImageCount: z.number().int().nonnegative(),
});

export type PageComparison = z.infer<typeof PageComparisonSchema>;

export const DocumentComparisonResponseSchema = z.object({
  doc1FileId: z.guid(),
  doc2FileId: z.guid(),
  doc1Filename: z.string(),
  doc2Filename: z.string(),
  doc1PageCount: z.number().int().nonnegative(),
  doc2PageCount: z.number().int().nonnegative(),
  doc1SizeBytes: z.number().int().nonnegative(),
  doc2SizeBytes: z.number().int().nonnegative(),
  identicalPagesCount: z.number().int().nonnegative(),
  modifiedPagesCount: z.number().int().nonnegative(),
  addedPagesCount: z.number().int().nonnegative(),
  removedPagesCount: z.number().int().nonnegative(),
  overallSimilarityPercent: z.number(),
  pages: z.array(PageComparisonSchema),
  metadataDiffs: z.record(z.string(), z.record(z.string(), z.string().nullable())),
  summary: z.string(),
  reportFileId: z.guid(),
  reportDownloadUrl: z.string(),
});

export type DocumentComparisonResponse = z.infer<typeof DocumentComparisonResponseSchema>;

// ==============================================================================
// Feature C: Document Security Inspection Schemas
// ==============================================================================

export const DecodedPermissionsSchema = z.object({
  canPrint: z.boolean(),
  canModify: z.boolean(),
  canCopy: z.boolean(),
  canAnnotate: z.boolean(),
  canFillForms: z.boolean(),
  canExtractAccessibility: z.boolean(),
  canAssemble: z.boolean(),
  canPrintHighQuality: z.boolean(),
});

export type DecodedPermissions = z.infer<typeof DecodedPermissionsSchema>;

export const ActiveContentIndicatorsSchema = z.object({
  hasJavascript: z.boolean(),
  javascriptActionCount: z.number().int().nonnegative(),
  hasLaunchActions: z.boolean(),
  launchActionCount: z.number().int().nonnegative(),
  hasEmbeddedFiles: z.boolean(),
  embeddedFileCount: z.number().int().nonnegative(),
  hasExternalUris: z.boolean(),
  externalUriCount: z.number().int().nonnegative(),
  externalUris: z.array(z.string()),
  hasOpenAction: z.boolean(),
});

export type ActiveContentIndicators = z.infer<typeof ActiveContentIndicatorsSchema>;

export const SecurityRiskIndicatorSchema = z.object({
  severity: z.enum(["high", "medium", "low", "info"]),
  title: z.string(),
  description: z.string(),
});

export type SecurityRiskIndicator = z.infer<typeof SecurityRiskIndicatorSchema>;

export const DocumentSecurityInspectionResponseSchema = z.object({
  fileId: z.guid(),
  isEncrypted: z.boolean(),
  encryptionAlgorithm: z.string().nullable().optional(),
  keyLengthBits: z.number().int().nullable().optional(),
  permissions: DecodedPermissionsSchema,
  totalSignatures: z.number().int().nonnegative(),
  signatures: z.array(SignatureVerificationItemSchema),
  activeContent: ActiveContentIndicatorsSchema,
  riskIndicators: z.array(SecurityRiskIndicatorSchema),
  isSafeVerdict: z.boolean(),
  summary: z.string(),
});

export type DocumentSecurityInspectionResponse = z.infer<
  typeof DocumentSecurityInspectionResponseSchema
>;
