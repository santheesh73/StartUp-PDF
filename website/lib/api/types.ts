export type {
  JobRequest,
  JobResponse,
  JobResultResponse,
  JobFileDescriptor,
  JobResult,
  JobStatus,
  JobErrorDetail,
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
