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
