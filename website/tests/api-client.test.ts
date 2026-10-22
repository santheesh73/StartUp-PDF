import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { StartupPdfApiClient, ApiError } from "../lib/api";

describe("StartupPdfApiClient Unit Tests", () => {
  let client: StartupPdfApiClient;
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    client = new StartupPdfApiClient({ baseUrl: "https://api.startup-pdf.test/api/v1" });
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("fetches health response successfully", async () => {
    const mockHealth = {
      status: "healthy",
      version: "1.0.0",
      timestamp: new Date().toISOString(),
      engines: { baseline: "available" },
    };

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => mockHealth,
    });

    const res = await client.getHealth();
    expect(res.status).toBe("healthy");
    expect(res.version).toBe("1.0.0");
    expect(globalThis.fetch).toHaveBeenCalledWith(
      "https://api.startup-pdf.test/api/v1/health",
      expect.objectContaining({ method: "GET" })
    );
  });

  it("submits job creation request with Idempotency-Key and correlation ID", async () => {
    const mockJobResponse = {
      jobId: "123e4567-e89b-12d3-a456-426614174000",
      toolId: "merge-pdf",
      status: "queued",
      progressPercent: 0,
      createdAt: new Date().toISOString(),
    };

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => mockJobResponse,
    });

    const jobReq = {
      toolId: "merge-pdf",
      files: [
        {
          fileId: "123e4567-e89b-12d3-a456-426614174001",
          filename: "input1.pdf",
        },
      ],
      parameters: { preserveBookmarks: true },
    };

    const res = await client.createJob(jobReq, {
      idempotencyKey: "test-idem-key-123",
      correlationId: "req-corr-456",
    });

    expect(res.jobId).toBe("123e4567-e89b-12d3-a456-426614174000");
    expect(res.status).toBe("queued");
    expect(globalThis.fetch).toHaveBeenCalledWith(
      "https://api.startup-pdf.test/api/v1/jobs",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          "Idempotency-Key": "test-idem-key-123",
          "X-Correlation-ID": "req-corr-456",
        }),
      })
    );
  });

  it("parses structured ErrorResponse on HTTP failure", async () => {
    const errorBody = {
      code: "TOOL_NOT_FOUND",
      message: "Tool 'unsupported-tool' does not exist in catalog",
      details: { requestedToolId: "unsupported-tool" },
      correlationId: "req-err-789",
      retryable: false,
    };

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 404,
      statusText: "Not Found",
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => errorBody,
    });

    await expect(
      client.getJob("123e4567-e89b-12d3-a456-426614174999")
    ).rejects.toThrow(ApiError);

    try {
      await client.getJob("123e4567-e89b-12d3-a456-426614174999");
    } catch (err) {
      const apiErr = err as ApiError;
      expect(apiErr.code).toBe("TOOL_NOT_FOUND");
      expect(apiErr.status).toBe(404);
      expect(apiErr.message).toBe("Tool 'unsupported-tool' does not exist in catalog");
      expect(apiErr.retryable).toBe(false);
      expect(apiErr.correlationId).toBe("req-err-789");
    }
  });

  it("retrieves job result successfully from /jobs/{job_id}/result", async () => {
    const mockResult = {
      jobId: "123e4567-e89b-12d3-a456-426614174000",
      status: "succeeded",
      result: {
        outputFileId: "223e4567-e89b-12d3-a456-426614174002",
        filename: "merged.pdf",
        sizeBytes: 8192,
        downloadUrl: "/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000/result",
        mimeType: "application/pdf",
      },
    };

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => mockResult,
    });

    const res = await client.getJobResult("123e4567-e89b-12d3-a456-426614174000");
    expect(res.jobId).toBe("123e4567-e89b-12d3-a456-426614174000");
    expect(res.status).toBe("succeeded");
    expect(res.result.outputFileId).toBe("223e4567-e89b-12d3-a456-426614174002");
    expect(globalThis.fetch).toHaveBeenCalledWith(
      "https://api.startup-pdf.test/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000/result",
      expect.objectContaining({ method: "GET" })
    );
  });

  it("throws 409 ApiError when /jobs/{job_id}/result returns conflict for incomplete job", async () => {
    const conflictError = {
      code: "CONFLICT",
      message: "Job '123e4567-e89b-12d3-a456-426614174000' has not succeeded (current status: 'processing').",
      details: { status: "processing" },
      retryable: false,
    };

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      statusText: "Conflict",
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => conflictError,
    });

    await expect(
      client.getJobResult("123e4567-e89b-12d3-a456-426614174000")
    ).rejects.toMatchObject({
      code: "CONFLICT",
      status: 409,
    });
  });

  it("uploads a file successfully and returns FileUploadResponse", async () => {
    const mockUploadResponse = {
      fileId: "123e4567-e89b-12d3-a456-426614174000",
      filename: "test.pdf",
      sizeBytes: 1024,
      contentType: "application/pdf",
      expiresAt: new Date().toISOString(),
      uploadedAt: new Date().toISOString(),
    };

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => mockUploadResponse,
    });

    const blob = new Blob(["dummy content"], { type: "application/pdf" });
    const res = await client.uploadFile(blob, "test.pdf", { correlationId: "upload-corr-1" });

    expect(res.fileId).toBe("123e4567-e89b-12d3-a456-426614174000");
    expect(res.filename).toBe("test.pdf");
    expect(res.sizeBytes).toBe(1024);
    expect(globalThis.fetch).toHaveBeenCalledWith(
      "https://api.startup-pdf.test/api/v1/files/upload",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({ "X-Correlation-ID": "upload-corr-1" }),
      })
    );
  });

  it("constructs correct download URL", () => {
    const url = client.getDownloadUrl("123e4567-e89b-12d3-a456-426614174000");
    expect(url).toBe("https://api.startup-pdf.test/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000/download");
  });

  it("supports configurable NEXT_PUBLIC_API_BASE_URL", () => {
    const customClient = new StartupPdfApiClient({
      baseUrl: "https://custom-domain.com/v1",
    });
    expect(customClient.getBaseUrl()).toBe("https://custom-domain.com/v1");
  });

  it("polls job status until reaching terminal succeeded state", async () => {
    const jobId = "123e4567-e89b-12d3-a456-426614174000";
    const jobQueued = {
      jobId,
      toolId: "rotate-pdf",
      status: "queued",
      progressPercent: 0,
      createdAt: new Date().toISOString(),
    };
    const jobProcessing = {
      jobId,
      toolId: "rotate-pdf",
      status: "processing",
      progressPercent: 40,
      createdAt: new Date().toISOString(),
    };
    const jobSucceeded = {
      jobId,
      toolId: "rotate-pdf",
      status: "succeeded",
      progressPercent: 100,
      createdAt: new Date().toISOString(),
      completedAt: new Date().toISOString(),
      result: {
        outputFileId: "223e4567-e89b-12d3-a456-426614174002",
        filename: "rotated.pdf",
        sizeBytes: 2048,
        downloadUrl: `/api/v1/jobs/${jobId}/download`,
      },
    };

    let callCount = 0;
    globalThis.fetch = vi.fn().mockImplementation(async () => {
      callCount++;
      const body = callCount === 1 ? jobQueued : callCount === 2 ? jobProcessing : jobSucceeded;
      return {
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => body,
      };
    });

    const progressReports: number[] = [];
    const finalJob = await client.pollJobStatus(jobId, {
      intervalMs: 10,
      backoffMultiplier: 1.0,
      onProgress: (j) => progressReports.push(j.progressPercent),
    });

    expect(finalJob.status).toBe("succeeded");
    expect(progressReports).toEqual([0, 40, 100]);
    expect(callCount).toBe(3);
  });

  it("aborts polling when caller AbortSignal triggers", async () => {
    const jobId = "123e4567-e89b-12d3-a456-426614174000";
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({
        jobId,
        toolId: "rotate-pdf",
        status: "processing",
        progressPercent: 20,
        createdAt: new Date().toISOString(),
      }),
    });

    const controller = new AbortController();
    setTimeout(() => controller.abort(), 15);

    await expect(
      client.pollJobStatus(jobId, {
        intervalMs: 50,
        signal: controller.signal,
      })
    ).rejects.toMatchObject({
      code: "POLLING_ABORTED",
    });
  });

  it("downloads job output, verifies %PDF- signature, and returns DownloadResult", async () => {
    const jobId = "123e4567-e89b-12d3-a456-426614174000";
    const validPdfBytes = new TextEncoder().encode("%PDF-1.7\n1 0 obj\n<<>>\nendobj\n");
    const blob = new Blob([validPdfBytes], { type: "application/pdf" });

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({
        "content-type": "application/pdf",
        "content-disposition": 'attachment; filename="output_rotated.pdf"',
      }),
      blob: async () => blob,
    });

    const result = await client.downloadJobOutput(jobId);
    expect(result.filename).toBe("output_rotated.pdf");
    expect(result.isValidPdf).toBe(true);
    expect(result.sizeBytes).toBe(validPdfBytes.length);
  });

  it("rejects downloaded output if %PDF- signature is corrupted", async () => {
    const jobId = "123e4567-e89b-12d3-a456-426614174000";
    const corruptBytes = new TextEncoder().encode("NOT A PDF FILE DATA");
    const blob = new Blob([corruptBytes], { type: "application/pdf" });

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/pdf" }),
      blob: async () => blob,
    });

    await expect(
      client.downloadJobOutput(jobId, { validatePdfSignature: true })
    ).rejects.toMatchObject({
      code: "CORRUPTED_OUTPUT_SIGNATURE",
      status: 502,
    });
  });

  it("cancels ongoing job via POST /jobs/{job_id}/cancel", async () => {
    const jobId = "123e4567-e89b-12d3-a456-426614174000";
    const cancelledJob = {
      jobId,
      toolId: "rotate-pdf",
      status: "cancelled",
      progressPercent: 30,
      createdAt: new Date().toISOString(),
      completedAt: new Date().toISOString(),
    };

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => cancelledJob,
    });

    const res = await client.cancelJob(jobId);
    expect(res.status).toBe("cancelled");
    expect(globalThis.fetch).toHaveBeenCalledWith(
      `https://api.startup-pdf.test/api/v1/jobs/${jobId}/cancel`,
      expect.objectContaining({ method: "POST" })
    );
  });
});
