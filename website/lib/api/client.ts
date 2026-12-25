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
import {
  DocumentInspectionResponse,
  DocumentInspectionResponseSchema,
  DocumentValidationResponse,
  DocumentValidationResponseSchema,
  EditingCapabilitiesResponse,
  EditingCapabilitiesResponseSchema,
  FormInspectionResponse,
  FormInspectionResponseSchema,
  MetadataUpdateRequest,
  MetadataUpdateRequestSchema,
  MetadataUpdateResponse,
  MetadataUpdateResponseSchema,
} from "../schemas/document";
import {
  DigitalSignatureRequestInput,
  DigitalSignatureRequestSchema,
  DocumentComparisonResponse,
  DocumentComparisonResponseSchema,
  DocumentSecurityInspectionResponse,
  DocumentSecurityInspectionResponseSchema,
  SignatureResponse,
  SignatureResponseSchema,
  SignatureVerificationResponse,
  SignatureVerificationResponseSchema,
} from "../schemas/security";
import {
  ApiClientConfig,
  ApiError,
  AuthCredentialsRequest,
  AuthLoginResponse,
  AuthRegisterResponse,
  AuthUserResponse,
  DownloadOptions,
  DownloadResult,
  JobPollingOptions,
  CompressionParameters,
  CompressionResponse,
  PdfAConformanceLevel,
  PdfAConversionResponse,
  PdfAValidationReport,
  AccessibilityInspectionResponse,
  AccessibilityRemediationOptions,
  AccessibilityRemediationResponse,
  OptimizationAnalysisResponse,
} from "./types";
import { isPdfSignatureValid, sanitizeFilename } from "../validation";

const DEFAULT_TIMEOUT_MS = 30_000;
// A 50 MB file takes minutes on a slow connection
const TRANSFER_TIMEOUT_MS = 15 * 60_000;
const MAX_POLL_FAILURES = 5;

type Send = (url: string, init: RequestInit) => Promise<Response>;

/** fetch() cannot report how much of a request has been sent, so uploads use XMLHttpRequest. */
function sendWithProgress(onProgress: (fraction: number) => void): Send {
  return (url, init) =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open(init.method ?? "GET", url);
      new Headers(init.headers).forEach((value, name) => xhr.setRequestHeader(name, value));
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) onProgress(event.loaded / event.total);
      };
      xhr.onload = () =>
        resolve(
          new Response(xhr.responseText, {
            status: xhr.status,
            headers: { "content-type": xhr.getResponseHeader("content-type") ?? "" },
          })
        );
      xhr.onerror = () => reject(new TypeError("The upload was interrupted."));
      xhr.onabort = () => reject(new DOMException("Aborted", "AbortError"));
      init.signal?.addEventListener("abort", () => xhr.abort(), { once: true });
      xhr.send(init.body as FormData);
    });
}

export class StartupPdfApiClient {
  private readonly baseUrl: string;
  private readonly timeoutMs: number;
  private readonly defaultHeaders: Record<string, string>;
  private authToken: string | null;
  private refreshing: Promise<boolean> | null = null;
  /** Called when a request needs a sign-in and the session could not be renewed. */
  onSignInNeeded: (() => void) | null = null;

  constructor(config: ApiClientConfig = {}) {
    // Configurable API base URL: check config -> NEXT_PUBLIC_API_BASE_URL -> NEXT_PUBLIC_API_URL -> /api/v1
    const envBase =
      process.env.NEXT_PUBLIC_API_BASE_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";
    this.baseUrl = (config.baseUrl ?? envBase).replace(/\/+$/, "");
    this.timeoutMs = config.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    this.defaultHeaders = {
      Accept: "application/json",
      ...config.defaultHeaders,
    };
    this.authToken = config.authToken ?? null;
  }

  getBaseUrl(): string {
    return this.baseUrl;
  }

  /**
   * Set or clear the in-memory Bearer access token (never logged or persisted to insecure storage).
   */
  setAuthToken(token: string | null): void {
    this.authToken = token ? token.trim() : null;
  }

  getAuthToken(): string | null {
    return this.authToken;
  }

  private buildAuthHeaders(): Record<string, string> {
    return this.authToken ? { Authorization: `Bearer ${this.authToken}` } : {};
  }

  /** Send a request. If the access token has expired, renew it once and send again. */
  private async authorizedFetch(
    url: string,
    init: RequestInit,
    send: Send = (u, i) => fetch(u, i)
  ): Promise<Response> {
    const attempt = () =>
      send(url, {
        ...init,
        headers: { ...(init.headers as Record<string, string>), ...this.buildAuthHeaders() },
      });
    const token = this.authToken;
    const response = await attempt();
    if (response.status !== 401) return response;
    // Another request may have renewed the token in the meantime
    if (this.authToken === token && !(await this.renewSession())) {
      this.onSignInNeeded?.();
      return response;
    }
    return attempt();
  }

  /** Renew the session with the cookie. Returns false if there is no valid session. */
  renewSession(): Promise<boolean> {
    const renew = async () => {
      try {
        await this.refreshSession();
        return true;
      } catch (err) {
        if (err instanceof ApiError && [400, 401, 403, 422].includes(err.status)) {
          this.setAuthToken(null);
          return false;
        }
        throw err;
      }
    };
    // A refresh token works once, so two tabs must not use it at the same time
    const locks = typeof navigator === "undefined" ? undefined : navigator.locks;
    this.refreshing ??= (
      locks ? locks.request("startup-pdf-session", renew).then((renewed) => renewed) : renew()
    ).finally(() => {
      this.refreshing = null;
    });
    return this.refreshing;
  }

  private async request<T>(
    path: string,
    options: RequestInit & { timeoutMs?: number; send?: Send } = {}
  ): Promise<T> {
    const url = `${this.baseUrl}${path.startsWith("/") ? path : `/${path}`}`;
    const { timeoutMs, send, ...init } = options;
    const timeout = timeoutMs ?? this.timeoutMs;
    const usesCookie = /^\/auth\/(login|refresh|logout)$/.test(path);

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeout);

    // Chain caller's abort signal if provided
    if (options.signal) {
      options.signal.addEventListener("abort", () => controller.abort());
    }

    try {
      const prepared: RequestInit = {
        ...init,
        signal: controller.signal,
        headers: { ...this.defaultHeaders, ...(options.headers as Record<string, string>) },
      };
      const response = usesCookie
        ? await fetch(url, {
            ...prepared,
            credentials: "include",
            headers: { ...prepared.headers, ...this.buildAuthHeaders() },
          })
        : await this.authorizedFetch(url, prepared, send);

      const contentType = response.headers.get("content-type") || "";
      const isJson = contentType.includes("application/json");

      if (!response.ok) {
        let code = `HTTP_${response.status}`;
        let message = response.statusText || `Request failed with status ${response.status}`;
        let details: Record<string, unknown> | undefined;
        let correlationId: string | undefined =
          response.headers.get("x-correlation-id") || undefined;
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
          code: options.signal?.aborted ? "REQUEST_ABORTED" : "REQUEST_TIMEOUT",
          message: options.signal?.aborted
            ? "The request was cancelled."
            : "The server did not answer in time.",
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
   * Register a new user account.
   */
  async register(
    credentials: AuthCredentialsRequest,
    signal?: AbortSignal
  ): Promise<AuthRegisterResponse> {
    return this.request<AuthRegisterResponse>("/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(credentials),
      signal,
    });
  }

  /**
   * Authenticate and store the issued Bearer access token in memory.
   */
  async login(
    credentials: AuthCredentialsRequest,
    signal?: AbortSignal
  ): Promise<AuthLoginResponse> {
    const res = await this.request<AuthLoginResponse>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(credentials),
      signal,
    });
    this.setAuthToken(res.accessToken);
    return res;
  }

  /**
   * Get a new access token with the refresh token, which only the browser's cookie holds.
   */
  async refreshSession(signal?: AbortSignal): Promise<AuthLoginResponse> {
    const res = await this.request<AuthLoginResponse>("/auth/refresh", {
      method: "POST",
      signal,
    });
    this.setAuthToken(res.accessToken);
    return res;
  }

  /**
   * Revoke current session token and clear client auth state.
   */
  async logout(signal?: AbortSignal): Promise<{ status: string }> {
    try {
      return await this.request<{ status: string }>("/auth/logout", {
        method: "POST",
        signal,
      });
    } finally {
      this.setAuthToken(null);
    }
  }

  /**
   * Fetch authenticated user profile.
   */
  async getMe(signal?: AbortSignal): Promise<AuthUserResponse> {
    return this.request<AuthUserResponse>("/auth/me", { method: "GET", signal });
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
    options: {
      correlationId?: string;
      signal?: AbortSignal;
      onProgress?: (fraction: number) => void;
    } = {}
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
      timeoutMs: TRANSFER_TIMEOUT_MS,
      send: options.onProgress ? sendWithProgress(options.onProgress) : undefined,
    });
    return FileUploadResponseSchema.parse(raw);
  }

  /**
   * Inspect deep document structure, metadata, fonts, images, and page metrics.
   */
  async inspectDocument(
    fileId: string,
    signal?: AbortSignal
  ): Promise<DocumentInspectionResponse> {
    const raw = await this.request<unknown>("/documents/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId }),
      signal,
    });
    return DocumentInspectionResponseSchema.parse(raw);
  }

  /**
   * Validate document structural integrity and ISO conformance checks.
   */
  async validateDocument(
    fileId: string,
    signal?: AbortSignal
  ): Promise<DocumentValidationResponse> {
    const raw = await this.request<unknown>("/documents/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId }),
      signal,
    });
    return DocumentValidationResponseSchema.parse(raw);
  }

  /**
   * Detect and inspect AcroForm interactive form fields.
   */
  async inspectForms(
    fileId: string,
    signal?: AbortSignal
  ): Promise<FormInspectionResponse> {
    const raw = await this.request<unknown>("/documents/forms/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId }),
      signal,
    });
    return FormInspectionResponseSchema.parse(raw);
  }

  /**
   * Non-destructively update standard document metadata dictionary.
   */
  async updateMetadata(
    request: MetadataUpdateRequest,
    signal?: AbortSignal
  ): Promise<MetadataUpdateResponse> {
    const validated = MetadataUpdateRequestSchema.parse(request);
    const raw = await this.request<unknown>("/documents/metadata", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(validated),
      signal,
    });
    return MetadataUpdateResponseSchema.parse(raw);
  }

  /**
   * Assess page-level editing capabilities and reflow limitations.
   */
  async getEditingCapabilities(
    fileId: string,
    pageNumber: number = 1,
    signal?: AbortSignal
  ): Promise<EditingCapabilitiesResponse> {
    const params = new URLSearchParams({
      fileId,
      pageNumber: String(pageNumber),
    });
    const raw = await this.request<unknown>(
      `/documents/edit/capabilities?${params.toString()}`,
      { method: "GET", signal }
    );
    return EditingCapabilitiesResponseSchema.parse(raw);
  }

  /**
   * Verify digital and visual signatures and cryptographic integrity in a PDF document.
   */
  async verifySignatures(
    fileId: string,
    signal?: AbortSignal
  ): Promise<SignatureVerificationResponse> {
    const raw = await this.request<unknown>("/signatures/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId }),
      signal,
    });
    return SignatureVerificationResponseSchema.parse(raw);
  }

  /**
   * Apply detached PKCS#7 CMS digital signature or visual stamp to document.
   */
  async signDocument(
    request: DigitalSignatureRequestInput,
    signal?: AbortSignal
  ): Promise<SignatureResponse> {
    const validated = DigitalSignatureRequestSchema.parse(request);
    const raw = await this.request<unknown>("/signatures/sign", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(validated),
      signal,
    });
    return SignatureResponseSchema.parse(raw);
  }

  /**
   * Generate an ephemeral 2048-bit RSA keypair and X.509 self-signed test certificate.
   */
  async generateSelfSignedCert(
    commonName?: string,
    signal?: AbortSignal
  ): Promise<{ certPem: string; keyPem: string; commonName: string; note: string }> {
    const params = new URLSearchParams();
    if (commonName) {
      params.set("common_name", commonName);
    }
    const qs = params.toString() ? `?${params.toString()}` : "";
    return this.request<{ certPem: string; keyPem: string; commonName: string; note: string }>(
      `/signatures/certificate/self-signed${qs}`,
      { method: "GET", signal }
    );
  }

  /**
   * Execute revision comparison between original and revised documents.
   */
  async compareDocuments(
    params: {
      doc1FileId: string;
      doc2FileId: string;
      doc1Filename?: string;
      doc2Filename?: string;
    },
    signal?: AbortSignal
  ): Promise<DocumentComparisonResponse> {
    const raw = await this.request<unknown>("/documents/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
      signal,
    });
    return DocumentComparisonResponseSchema.parse(raw);
  }

  /**
   * Deeply inspect PDF encryption algorithms, /P permissions mask, and active content indicators.
   */
  async inspectDocumentSecurity(
    fileId: string,
    signal?: AbortSignal
  ): Promise<DocumentSecurityInspectionResponse> {
    const raw = await this.request<unknown>("/documents/security/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId }),
      signal,
    });
    return DocumentSecurityInspectionResponseSchema.parse(raw);
  }

  /**
   * Deeply analyze PDF optimization opportunities (streams, fonts, images, metadata).
   */
  async analyzeOptimization(
    fileId: string,
    signal?: AbortSignal
  ): Promise<OptimizationAnalysisResponse> {
    return this.request<OptimizationAnalysisResponse>("/optimization/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId }),
      signal,
    });
  }

  /**
   * Compress PDF document with profile-based stream and image optimization.
   */
  async compressPdf(
    fileId: string,
    parameters: CompressionParameters = {},
    signal?: AbortSignal
  ): Promise<CompressionResponse> {
    return this.request<CompressionResponse>("/optimization/compress", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId, parameters }),
      signal,
    });
  }

  /**
   * Convert standard PDF into ISO 19005 compliant PDF/A archival format.
   */
  async convertPdfA(
    fileId: string,
    conformanceLevel: PdfAConformanceLevel = "PDF/A-1b",
    signal?: AbortSignal
  ): Promise<PdfAConversionResponse> {
    return this.request<PdfAConversionResponse>("/optimization/pdfa/convert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId, conformanceLevel }),
      signal,
    });
  }

  /**
   * Validate document against ISO 19005 standards rules.
   */
  async validatePdfA(
    fileId: string,
    conformanceLevel: PdfAConformanceLevel = "PDF/A-1b",
    signal?: AbortSignal
  ): Promise<PdfAValidationReport> {
    return this.request<PdfAValidationReport>("/optimization/pdfa/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId, conformanceLevel }),
      signal,
    });
  }

  /**
   * Inspect document structural accessibility conformance (headings, alt text, language, tags).
   */
  async inspectAccessibility(
    fileId: string,
    signal?: AbortSignal
  ): Promise<AccessibilityInspectionResponse> {
    return this.request<AccessibilityInspectionResponse>("/optimization/accessibility/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId }),
      signal,
    });
  }

  /**
   * Apply non-destructive accessibility remediations (title, language, form tooltips).
   */
  async remediateAccessibility(
    fileId: string,
    options: AccessibilityRemediationOptions,
    signal?: AbortSignal
  ): Promise<AccessibilityRemediationResponse> {
    return this.request<AccessibilityRemediationResponse>("/optimization/accessibility/remediate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fileId, ...options }),
      signal,
    });
  }

  /**
   * Download file or output artifact by ID and validate file signature.
   */
  async downloadFile(
    fileId: string,
    options: DownloadOptions = {}
  ): Promise<DownloadResult> {
    const url = `${this.baseUrl}/files/${encodeURIComponent(fileId)}/download`;
    return this.downloadFromUrl(url, fileId, options);
  }

  /**
   * Get direct download URL for job output artifact.
   */
  getDownloadUrl(jobId: string): string {
    return `${this.baseUrl}/jobs/${encodeURIComponent(jobId)}/download`;
  }

  /**
   * Poll job status until reaching a terminal state (succeeded, failed, cancelled, expired).
   * Implements exponential backoff and caller abort cancellation.
   */
  async pollJobStatus(
    jobId: string,
    options: JobPollingOptions = {}
  ): Promise<JobResponse> {
    const intervalMs = options.intervalMs ?? 1500;
    const maxAttempts = options.maxAttempts ?? 60;
    const backoffMultiplier = options.backoffMultiplier ?? 1.2;
    const maxIntervalMs = options.maxIntervalMs ?? 5000;

    let currentDelay = intervalMs;
    let attempts = 0;
    let failures = 0;

    while (attempts < maxAttempts) {
      if (options.signal?.aborted) {
        throw new ApiError({
          code: "POLLING_ABORTED",
          message: "Job status polling was cancelled by caller.",
          status: 0,
          retryable: false,
        });
      }

      let job: JobResponse | null = null;
      try {
        job = await this.getJob(jobId, options.signal);
        failures = 0;
      } catch (err) {
        // The job goes on while the connection is interrupted
        const retry = err instanceof ApiError && err.retryable && !options.signal?.aborted;
        if (!retry || ++failures >= MAX_POLL_FAILURES) throw err;
      }
      if (job) options.onProgress?.(job);

      if (
        job?.status === "succeeded" ||
        job?.status === "failed" ||
        job?.status === "cancelled" ||
        job?.status === "expired" ||
        job?.status === "completed"
      ) {
        return job;
      }

      attempts++;
      if (attempts >= maxAttempts) break;

      await new Promise<void>((resolve, reject) => {
        const timer = setTimeout(() => resolve(), currentDelay);
        if (options.signal) {
          options.signal.addEventListener(
            "abort",
            () => {
              clearTimeout(timer);
              reject(
                new ApiError({
                  code: "POLLING_ABORTED",
                  message: "Job status polling was cancelled by caller.",
                  status: 0,
                  retryable: false,
                })
              );
            },
            { once: true }
          );
        }
      });

      currentDelay = Math.min(currentDelay * backoffMultiplier, maxIntervalMs);
    }

    throw new ApiError({
      code: "POLLING_TIMEOUT",
      message: `Job ${jobId} did not reach a terminal state within ${maxAttempts} polling attempts.`,
      status: 408,
      retryable: true,
    });
  }

  /**
   * Download processed output document and validate file signature.
   */
  async downloadJobOutput(
    jobId: string,
    options: DownloadOptions = {}
  ): Promise<DownloadResult> {
    return this.downloadFromUrl(this.getDownloadUrl(jobId), jobId, options);
  }

  private async downloadFromUrl(
    url: string,
    artifactId: string,
    options: DownloadOptions = {}
  ): Promise<DownloadResult> {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), TRANSFER_TIMEOUT_MS);

    if (options.signal) {
      options.signal.addEventListener("abort", () => controller.abort());
    }

    try {
      const response = await this.authorizedFetch(url, {
        method: "GET",
        signal: controller.signal,
        headers: { Accept: "*/*" },
      });

      if (!response.ok) {
        let code = `HTTP_${response.status}`;
        let message = `Failed to download output document (${response.statusText || response.status}).`;

        try {
          const raw = await response.json();
          if (raw && typeof raw === "object") {
            const bodyObj = raw as Record<string, unknown>;
            code = String(bodyObj.code || code);
            message = String(bodyObj.message || bodyObj.detail || message);
          }
        } catch {
          // Response is not JSON (e.g. standard 404/500 text)
        }

        throw new ApiError({
          code,
          message,
          status: response.status,
          retryable: response.status >= 500,
        });
      }

      let filename = options.overrideFilename;
      if (!filename) {
        const disposition = response.headers.get("content-disposition") ?? "";
        const encoded = disposition.match(/filename\*=UTF-8''([^;]+)/i);
        const plain = disposition.match(/filename=["']?([^"';]+)["']?/i);
        filename = encoded ? decodeURIComponent(encoded[1]) : plain?.[1].trim();
      }
      filename = sanitizeFilename(filename || `startup_pdf_${artifactId.slice(0, 8)}.pdf`);

      const blob = await response.blob();
      const type = response.headers.get("content-type") ?? "application/pdf";
      let isValidPdf = type.includes("application/pdf");

      if (isValidPdf && options.validatePdfSignature !== false) {
        const buffer = await blob.slice(0, 1024).arrayBuffer();
        isValidPdf = isPdfSignatureValid(buffer);
        if (!isValidPdf) {
          throw new ApiError({
            code: "CORRUPTED_OUTPUT_SIGNATURE",
            message: "The downloaded file is not a PDF. Try the download again.",
            status: 502,
            retryable: false,
          });
        }
      }

      return {
        blob,
        filename,
        sizeBytes: blob.size,
        isValidPdf,
      };
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err instanceof Error && err.name === "AbortError") {
        throw new ApiError({
          code: "DOWNLOAD_TIMEOUT",
          message: "Download request timed out or was aborted.",
          status: 408,
          retryable: true,
        });
      }
      throw new ApiError({
        code: "NETWORK_ERROR",
        message: err instanceof Error ? err.message : "Download failed due to network error",
        status: 0,
        retryable: true,
      });
    } finally {
      clearTimeout(timeout);
    }
  }

  /**
   * Helper to trigger browser file download with prompt cleanup of object URL.
   */
  triggerBrowserDownload(result: DownloadResult | { blob: Blob; filename: string }): void {
    if (typeof window === "undefined" || !window.URL) return;
    const objectUrl = window.URL.createObjectURL(result.blob);
    try {
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = sanitizeFilename(result.filename);
      anchor.style.display = "none";
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
    } finally {
      setTimeout(() => {
        window.URL.revokeObjectURL(objectUrl);
      }, 1000);
    }
  }
}

export const apiClient = new StartupPdfApiClient();
