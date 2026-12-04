import type { JobResponse } from "../schemas/job";

export type {
  JobRequest,
  JobResponse,
  JobResultResponse,
  JobFileDescriptor,
  JobResult,
  JobStatus,
  JobErrorDetail,
  FileUploadResponse,
} from "../schemas/job";

export type {
  ToolCategory,
  ExecutionMode,
  ToolAvailability,
  ToolSummary,
  ToolItem,
  ToolListResponse,
  HealthResponse,
  ErrorResponse,
} from "../schemas/catalog";

export type {
  PageAnalysis,
  DocumentInspectionResponse,
  FormField,
  FormInspectionResponse,
  ValidationCheck,
  DocumentValidationResponse,
  MetadataUpdateRequest,
  MetadataUpdateResponse,
  EditingCapabilitiesResponse,
} from "../schemas/document";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details?: Record<string, unknown>;
  readonly correlationId?: string;
  readonly retryable: boolean;

  constructor({
    message,
    code,
    status,
    details,
    correlationId,
    retryable = false,
  }: {
    message: string;
    code: string;
    status: number;
    details?: Record<string, unknown>;
    correlationId?: string;
    retryable?: boolean;
  }) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
    this.correlationId = correlationId;
    this.retryable = retryable;
  }
}

export interface ApiClientConfig {
  baseUrl?: string;
  timeoutMs?: number;
  defaultHeaders?: Record<string, string>;
  authToken?: string | null;
}

export interface JobPollingOptions {
  intervalMs?: number;
  maxAttempts?: number;
  backoffMultiplier?: number;
  maxIntervalMs?: number;
  signal?: AbortSignal;
  onProgress?: (job: JobResponse) => void;
}

export interface DownloadResult {
  blob: Blob;
  filename: string;
  sizeBytes: number;
  isValidPdf: boolean;
}

export interface DownloadOptions {
  signal?: AbortSignal;
  validatePdfSignature?: boolean;
  overrideFilename?: string;
}

// ----------------------------------------------------------------------------
// Phase 13: Advanced PDF Optimization, Archiving & Accessibility Types
// ----------------------------------------------------------------------------

export type CompressionProfile = "recommended" | "high_quality" | "maximum" | "custom";

export interface CompressionParameters {
  profile?: CompressionProfile;
  compressionLevel?: number;
  downsampleImages?: boolean;
  targetDpi?: number;
  imageQuality?: number;
  stripMetadata?: boolean;
  removeUnusedObjects?: boolean;
}

export interface CompressionReport {
  originalSizeBytes: number;
  optimizedSizeBytes: number;
  bytesSaved: number;
  percentChange: number;
  compressionProfile: string;
  operationsApplied: string[];
  qualityWarnings: string[];
  hasSignatures: boolean;
  signatureWarning?: string | null;
  isValidated: boolean;
}

export interface CompressionResponse {
  outputFileId: string;
  filename: string;
  report: CompressionReport;
}

export type PdfAConformanceLevel = "PDF/A-1b" | "PDF/A-2b" | "PDF/A-3b";

export interface PdfAValidationCheck {
  rule: string;
  description: string;
  passed: boolean;
  severity: "ERROR" | "WARNING" | "INFO";
  message: string;
}

export interface PdfAValidationReport {
  conformanceLevel: string;
  isCompliant: boolean;
  status: "PASSED" | "FAILED" | "UNAVAILABLE";
  checks: PdfAValidationCheck[];
  warnings: string[];
  unsupportedFeatures: string[];
}

export interface PdfAConversionResponse {
  outputFileId: string;
  filename: string;
  conformanceLevel: string;
  validation: PdfAValidationReport;
  warnings: string[];
}

export interface AccessibilityFinding {
  id: string;
  category: string;
  severity: "error" | "warning" | "info" | "not_evaluated";
  message: string;
  pageNumber?: number | null;
  remediation: string;
}

export interface AccessibilityInspectionResponse {
  fileId: string;
  isTagged: boolean;
  hasTitle: boolean;
  title?: string | null;
  hasLanguage: boolean;
  language?: string | null;
  headingCount: number;
  imageCount: number;
  imagesWithAltText: number;
  formFieldCount: number;
  formFieldsWithLabels: number;
  hasLogicalStructure: boolean;
  overallScore: number;
  complianceEstimate: string;
  findings: AccessibilityFinding[];
  disclaimer: string;
}

export interface AccessibilityRemediationOptions {
  title?: string;
  language?: string;
  formFieldLabels?: Record<string, string>;
  imageAltTexts?: Record<string, string>;
}

export interface AccessibilityRemediationResponse {
  outputFileId: string;
  filename: string;
  appliedRemediations: string[];
  updatedProperties: Record<string, unknown>;
}

export interface OptimizationOpportunity {
  category: string;
  impact: string;
  estimatedSavingsBytes: number;
  description: string;
  recommendation: string;
}

export interface OptimizationAnalysisResponse {
  fileId: string;
  fileSizeBytes: number;
  pageCount: number;
  imageCount: number;
  estimatedImageBytes: number;
  fontCount: number;
  embeddedFontCount: number;
  streamCount: number;
  uncompressedStreamCount: number;
  metadataBytes: number;
  orphanObjectCount: number;
  hasSignatures: boolean;
  signatureCount: number;
  opportunities: OptimizationOpportunity[];
  summary: string;
}

export interface AuthCredentialsRequest {
  email: string;
  password: string;
}

export interface AuthLoginResponse {
  accessToken: string;
  refreshToken: string;
  tokenType: string;
  expiresIn: number;
  userId: string;
  email: string;
}

export interface AuthRegisterResponse {
  userId: string;
  email: string;
}

export interface AuthUserResponse {
  userId: string;
  email: string;
}
