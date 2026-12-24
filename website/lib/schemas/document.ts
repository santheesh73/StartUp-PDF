import { z } from "zod";

export const PageAnalysisSchema = z.object({
  pageNumber: z.number().int().positive(),
  width: z.number(),
  height: z.number(),
  effectiveWidth: z.number(),
  effectiveHeight: z.number(),
  rotation: z.number().int(),
  hasExtractableText: z.boolean(),
  estimatedTextCharacters: z.number().int(),
  estimatedTextLines: z.number().int(),
  imageCount: z.number().int(),
  hasImages: z.boolean(),
  annotationCount: z.number().int(),
  formFieldCount: z.number().int(),
  appearsScanned: z.boolean(),
  needsOcr: z.boolean(),
  analysisMethod: z.record(z.string(), z.string()),
});

export type PageAnalysis = z.infer<typeof PageAnalysisSchema>;

export const DocumentInspectionResponseSchema = z.object({
  fileId: z.guid(),
  pdfVersion: z.string(),
  fileSizeBytes: z.number().int().nonnegative(),
  pageCount: z.number().int().positive(),
  isEncrypted: z.boolean(),
  metadata: z.record(z.string(), z.string().nullable()),
  embeddedFonts: z.array(z.string()),
  embeddedImageCount: z.number().int().nonnegative(),
  annotationCount: z.number().int().nonnegative(),
  annotationsSummary: z.array(z.record(z.string(), z.unknown())),
  hasAcroForm: z.boolean(),
  hasXfa: z.boolean(),
  formFieldCount: z.number().int().nonnegative(),
  hasExtractableText: z.boolean(),
  scannedPagesCount: z.number().int().nonnegative(),
  needsOcr: z.boolean(),
  pages: z.array(PageAnalysisSchema),
  warnings: z.array(z.string()),
});

export type DocumentInspectionResponse = z.infer<typeof DocumentInspectionResponseSchema>;

export const FormFieldSchema = z.object({
  name: z.string(),
  fieldType: z.string(),
  value: z.union([z.string(), z.boolean()]).nullable().optional(),
  defaultValue: z.union([z.string(), z.boolean()]).nullable().optional(),
  readOnly: z.boolean(),
  required: z.boolean(),
  multiline: z.boolean(),
  options: z.array(z.string()),
  page: z.number().int().nullable().optional(),
  rect: z.array(z.number()).nullable().optional(),
  objectId: z.number().int(),
});

export type FormField = z.infer<typeof FormFieldSchema>;

export const FormInspectionResponseSchema = z.object({
  fileId: z.guid(),
  hasAcroForm: z.boolean(),
  hasXfa: z.boolean(),
  pageCount: z.number().int().positive(),
  fieldCount: z.number().int().nonnegative(),
  fields: z.array(FormFieldSchema),
  warnings: z.array(z.string()),
});

export type FormInspectionResponse = z.infer<typeof FormInspectionResponseSchema>;

export const ValidationCheckSchema = z.object({
  name: z.string(),
  passed: z.boolean(),
  message: z.string(),
});

export type ValidationCheck = z.infer<typeof ValidationCheckSchema>;

export const DocumentValidationResponseSchema = z.object({
  fileId: z.guid(),
  isValid: z.boolean(),
  validationScope: z.string(),
  pageCount: z.number().int().positive(),
  fileSizeBytes: z.number().int().nonnegative(),
  isEncrypted: z.boolean(),
  hasAcroForm: z.boolean(),
  formFieldCount: z.number().int().nonnegative(),
  annotationCount: z.number().int().nonnegative(),
  checks: z.array(ValidationCheckSchema),
  errors: z.array(z.string()),
  warnings: z.array(z.string()),
});

export type DocumentValidationResponse = z.infer<typeof DocumentValidationResponseSchema>;

export const MetadataUpdateRequestSchema = z.object({
  fileId: z.guid(),
  title: z.string().max(512).optional().nullable(),
  author: z.string().max(512).optional().nullable(),
  subject: z.string().max(1024).optional().nullable(),
  keywords: z.string().max(1024).optional().nullable(),
});

export type MetadataUpdateRequest = z.infer<typeof MetadataUpdateRequestSchema>;

export const MetadataUpdateResponseSchema = z.object({
  outputFileId: z.guid(),
  filename: z.string(),
  downloadUrl: z.string(),
  pageCount: z.number().int().positive(),
  previousMetadata: z.record(z.string(), z.string().nullable()),
  updatedMetadata: z.record(z.string(), z.string().nullable()),
});

export type MetadataUpdateResponse = z.infer<typeof MetadataUpdateResponseSchema>;

export const EditingCapabilitiesResponseSchema = z.object({
  pageNumber: z.number().int().positive(),
  hasExtractableText: z.boolean(),
  appearsScanned: z.boolean(),
  nativeTextReflowSupported: z.boolean(),
  nativeExactTextReplaceSupported: z.boolean(),
  overlayEditingSupported: z.boolean(),
  limitationNote: z.string(),
});

export type EditingCapabilitiesResponse = z.infer<typeof EditingCapabilitiesResponseSchema>;
