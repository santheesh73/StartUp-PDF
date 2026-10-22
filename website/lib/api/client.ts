import {
  HealthResponse,
  HealthResponseSchema,
  ToolListResponse,
  ToolListResponseSchema,
  ErrorResponseSchema,
} from "../schemas/catalog";
import {
  FileUploadResponse,
  FileUploadResponseSchema,
  JobRequest,
  JobRequestSchema,
  JobResponse,
  JobResponseSchema,
  JobResultResponse,
  JobResultResponseSchema,
} from "../schemas/job";
import { ApiClientConfig, ApiError } from "./types";

const DEFAULT_TIMEOUT_MS = 30_000;

export class StartupPdfApiClient {
  private readonly baseUrl: string;
  private readonly timeoutMs: number;
  private readonly defaultHeaders: Record<string, string>;

  constructor(config: ApiClientConfig = {}) {
    // Fall back to relative /api/v1 or environment variable
    this.baseUrl = (config.baseUrl ?? process.env.NEXT_PUBLIC_API_URL ?? "/api/v1").replace(/\/+$/, "");
    this.timeoutMs = config.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    this.defaultHeaders = {
      Accept: "application/json",
      ...config.defaultHeaders,
    };
  }

  private async request<T>(
    path: string,
    options: RequestInit & { timeoutMs?: number } = {}
  ): Promise<T> {
    const url = `${this.baseUrl}${path.startsWith("/") ? path : `/${path}`}`;
    const timeout = options.timeoutMs ?? this.timeoutMs;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeout);

    // Chain caller's abort signal if provided
    if (options.signal) {
      options.signal.addEventListener("abort", () => controller.abort());
    }

    try {
      const response = await fetch(url, {
        ...options,
        signal: controller.signal,
        headers: {
          ...this.defaultHeaders,
          ...options.headers,
        },
      });

      const contentType = response.headers.get("content-type") || "";
      const isJson = contentType.includes("application/json");

      if (!response.ok) {
        let code = `HTTP_${response.status}`;
        let message = response.statusText || `Request failed with status ${response.status}`;
        let details: Record<string, unknown> | undefined;
        let correlationId: string | undefined = response.headers.get("x-correlation-id") || undefined;
        let retryable = response.status >= 500 && response.status !== 501;

        if (isJson) {
          try {
            const rawBody = await response.json();
            const errorParse = ErrorResponseSchema.safeParse(rawBody);
            if (errorParse.success) {
              code = errorParse.data.code;
              message = errorParse.data.message;
              details = errorParse.data.details;
              correlationId = errorParse.data.correlationId ?? correlationId;
              if (typeof errorParse.data.retryable === "boolean") {
                retryable = errorParse.data.retryable;
              }
            } else if (rawBody && typeof rawBody === "object") {
              const bodyObj = rawBody as Record<string, unknown>;
              code = String(bodyObj.code || bodyObj.error || code);
              message = String(bodyObj.message || bodyObj.detail || message);
              if (bodyObj.details && typeof bodyObj.details === "object") {
                details = bodyObj.details as Record<string, unknown>;
              }
            }
          } catch {
            // Ignore parse errors on failed response body
          }
        }

        throw new ApiError({
          code,
          message,
          status: response.status,
          details,
          correlationId,
          retryable,
        });
      }

      if (!isJson) {
        return (await response.text()) as unknown as T;
      }

      return (await response.json()) as T;
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        throw err;
      }
      if (err instanceof Error && err.name === "AbortError") {
        throw new ApiError({
          code: "REQUEST_TIMEOUT",
          message: `Request timed out after ${timeout}ms`,
          status: 408,
          retryable: true,
        });
      }
      throw new ApiError({
        code: "NETWORK_ERROR",
        message: err instanceof Error ? err.message : "Network request failed",
        status: 0,
        retryable: true,
      });
    } finally {
      clearTimeout(timeoutId);
    }
  }

  /**
   * Check operational health of backend services.
   */
  async getHealth(signal?: AbortSignal): Promise<HealthResponse> {
    const raw = await this.request<unknown>("/health", { method: "GET", signal });
    return HealthResponseSchema.parse(raw);
  }

  /**
   * Retrieve list of supported tools matching product catalog.
   */
  async listTools(signal?: AbortSignal): Promise<ToolListResponse> {
    const raw = await this.request<unknown>("/tools", { method: "GET", signal });
    return ToolListResponseSchema.parse(raw);
  }

  /**
   * Submit an asynchronous PDF processing job.
   */
  async createJob(
    request: JobRequest,
    options: {
      idempotencyKey?: string;
      correlationId?: string;
      signal?: AbortSignal;
    } = {}
  ): Promise<JobResponse> {
    const validatedRequest = JobRequestSchema.parse(request);
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (options.idempotencyKey) {
      headers["Idempotency-Key"] = options.idempotencyKey;
    }
    if (options.correlationId) {
      headers["X-Correlation-ID"] = options.correlationId;
    }

    const raw = await this.request<unknown>("/jobs", {
      method: "POST",
      headers,
      body: JSON.stringify(validatedRequest),
      signal: options.signal,
    });
    return JobResponseSchema.parse(raw);
  }

  /**
   * Retrieve current lifecycle status of a job.
   */
  async getJob(jobId: string, signal?: AbortSignal): Promise<JobResponse> {
    const raw = await this.request<unknown>(`/jobs/${encodeURIComponent(jobId)}`, {
      method: "GET",
      signal,
    });
    return JobResponseSchema.parse(raw);
  }

  /**
   * Retrieve the output result of a succeeded job.
   */
  async getJobResult(jobId: string, signal?: AbortSignal): Promise<JobResultResponse> {
    const raw = await this.request<unknown>(`/jobs/${encodeURIComponent(jobId)}/result`, {
      method: "GET",
      signal,
    });
    return JobResultResponseSchema.parse(raw);
  }

  /**
   * Cancel an ongoing processing job.
   */
  async cancelJob(jobId: string, signal?: AbortSignal): Promise<JobResponse> {
    const raw = await this.request<unknown>(`/jobs/${encodeURIComponent(jobId)}/cancel`, {
      method: "POST",
      signal,
    });
    return JobResponseSchema.parse(raw);
  }

  /**
   * Upload a PDF file to private backend temporary storage.
   */
  async uploadFile(
    file: File | Blob,
    filename?: string,
    options: { correlationId?: string; signal?: AbortSignal } = {}
  ): Promise<FileUploadResponse> {
    const formData = new FormData();
    if (typeof File !== "undefined" && file instanceof File) {
      formData.append("file", file);
    } else {
      formData.append("file", file, filename || "document.pdf");
    }

    const headers: Record<string, string> = {};
    if (options.correlationId) {
      headers["X-Correlation-ID"] = options.correlationId;
    }

    const raw = await this.request<unknown>("/files/upload", {
      method: "POST",
      headers,
      body: formData,
      signal: options.signal,
    });
    return FileUploadResponseSchema.parse(raw);
  }

  /**
   * Get direct download URL for job output artifact.
   */
  getDownloadUrl(jobId: string): string {
    return `${this.baseUrl}/jobs/${encodeURIComponent(jobId)}/download`;
  }
}

export const apiClient = new StartupPdfApiClient();
