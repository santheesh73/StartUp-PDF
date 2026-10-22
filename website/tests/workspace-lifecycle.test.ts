import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { StartupPdfApiClient, ApiError } from "../lib/api";
import { validatePdfFile, validateRotationParameters } from "../lib/validation";
import { getToolById } from "../lib/catalog";

describe("Workspace End-to-End Processing Lifecycle Tests", () => {
  let client: StartupPdfApiClient;
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    client = new StartupPdfApiClient({ baseUrl: "https://api.startup-pdf.test/api/v1" });
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("completes full happy-path lifecycle: validate -> upload -> create -> poll -> download", async () => {
    const tool = getToolById("rotate-pdf");
    expect(tool?.isOnlineSupported).toBe(true);

    // 1. Client-Side Validation
    const mockFile = new File(["%PDF-1.7\nSample document content %%EOF"], "contract.pdf", {
      type: "application/pdf",
    });
    const fileValid = validatePdfFile(mockFile);
    expect(fileValid.valid).toBe(true);

    const paramsValid = validateRotationParameters({ angle: 90, pages: "all" });
    expect(paramsValid.valid).toBe(true);

    // 2. Upload Mock
    const uploadId = "11111111-1111-1111-1111-111111111111";
    const jobId = "22222222-2222-2222-2222-222222222222";
    const outputFileId = "33333333-3333-3333-3333-333333333333";

    let step = 0;
    globalThis.fetch = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
      if (url.endsWith("/files/upload") && init?.method === "POST") {
        return {
          ok: true,
          headers: new Headers({ "content-type": "application/json" }),
          json: async () => ({
            fileId: uploadId,
            filename: "contract.pdf",
            sizeBytes: mockFile.size,
            contentType: "application/pdf",
            expiresAt: new Date(Date.now() + 3600000).toISOString(),
            uploadedAt: new Date().toISOString(),
          }),
        };
      }

      if (url.endsWith("/jobs") && init?.method === "POST") {
        return {
          ok: true,
          headers: new Headers({ "content-type": "application/json" }),
          json: async () => ({
            jobId,
            toolId: "rotate-pdf",
            status: "queued",
            progressPercent: 0,
            createdAt: new Date().toISOString(),
          }),
        };
      }

      if (url.includes(`/jobs/${jobId}`) && !url.endsWith("/download") && !url.endsWith("/cancel")) {
        step++;
        if (step === 1) {
          return {
            ok: true,
            headers: new Headers({ "content-type": "application/json" }),
            json: async () => ({
              jobId,
              toolId: "rotate-pdf",
              status: "processing",
              progressPercent: 40,
              createdAt: new Date().toISOString(),
            }),
          };
        }
        return {
          ok: true,
          headers: new Headers({ "content-type": "application/json" }),
          json: async () => ({
            jobId,
            toolId: "rotate-pdf",
            status: "succeeded",
            progressPercent: 100,
            createdAt: new Date().toISOString(),
            completedAt: new Date().toISOString(),
            result: {
              outputFileId,
              filename: "contract_processed.pdf",
              sizeBytes: 1024,
              downloadUrl: `/api/v1/jobs/${jobId}/download`,
              mimeType: "application/pdf",
              expiresAt: new Date(Date.now() + 3600000).toISOString(),
            },
          }),
        };
      }

      if (url.endsWith(`/jobs/${jobId}/download`)) {
        const pdfContent = new TextEncoder().encode("%PDF-1.7\nRotated PDF Output\n%%EOF");
        const outBlob = new Blob([pdfContent], { type: "application/pdf" });
        return {
          ok: true,
          headers: new Headers({
            "content-type": "application/pdf",
            "content-disposition": 'attachment; filename="contract_processed.pdf"',
          }),
          blob: async () => outBlob,
        };
      }

      throw new Error(`Unexpected request to ${url}`);
    });

    // Execute Upload
    const uploadRes = await client.uploadFile(mockFile, mockFile.name);
    expect(uploadRes.fileId).toBe(uploadId);

    // Execute Job Creation
    const jobRes = await client.createJob({
      toolId: "rotate-pdf",
      parameters: { angle: 90, pages: "all" },
      files: [
        {
          fileId: uploadRes.fileId,
          filename: uploadRes.filename,
          sizeBytes: uploadRes.sizeBytes,
          contentType: uploadRes.contentType,
        },
      ],
    });
    expect(jobRes.jobId).toBe(jobId);
    expect(jobRes.status).toBe("queued");

    // Execute Polling
    const finalJob = await client.pollJobStatus(jobRes.jobId, { intervalMs: 5 });
    expect(finalJob.status).toBe("succeeded");
    expect(finalJob.result?.filename).toBe("contract_processed.pdf");

    // Execute Download
    const downloadRes = await client.downloadJobOutput(finalJob.jobId);
    expect(downloadRes.filename).toBe("contract_processed.pdf");
    expect(downloadRes.isValidPdf).toBe(true);
    expect(downloadRes.sizeBytes).toBeGreaterThan(0);
  });

  it("handles cooperative job cancellation while queued or processing", async () => {
    const jobId = "44444444-4444-4444-4444-444444444444";

    globalThis.fetch = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
      if (url.endsWith(`/jobs/${jobId}/cancel`) && init?.method === "POST") {
        return {
          ok: true,
          headers: new Headers({ "content-type": "application/json" }),
          json: async () => ({
            jobId,
            toolId: "rotate-pdf",
            status: "cancelled",
            progressPercent: 25,
            createdAt: new Date().toISOString(),
            completedAt: new Date().toISOString(),
          }),
        };
      }
      throw new Error(`Unexpected request to ${url}`);
    });

    const cancelledJob = await client.cancelJob(jobId);
    expect(cancelledJob.status).toBe("cancelled");
  });

  it("handles expired jobs gracefully", async () => {
    const jobId = "55555555-5555-5555-5555-555555555555";

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({
        jobId,
        toolId: "rotate-pdf",
        status: "expired",
        progressPercent: 100,
        createdAt: new Date(Date.now() - 7200000).toISOString(),
      }),
    });

    const job = await client.getJob(jobId);
    expect(job.status).toBe("expired");
  });

  it("handles backend engine under evaluation for unintegrated tools", async () => {
    const jobId = "66666666-6666-6666-6666-666666666666";

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({
        jobId,
        toolId: "merge-pdf",
        status: "queued",
        progressPercent: 0,
        createdAt: new Date().toISOString(),
        error: {
          code: "ENGINE_UNDER_EVALUATION",
          message: "Tool 'merge-pdf' is valid but underlying processing engine is under evaluation.",
          details: { candidateEngines: ["pikepdf", "qpdf", "PDFium"] },
          retryable: false,
        },
      }),
    });

    const job = await client.createJob({
      toolId: "merge-pdf",
      parameters: {},
      files: [{ fileId: "123e4567-e89b-12d3-a456-426614174000", filename: "doc.pdf" }],
    });

    expect(job.error?.code).toBe("ENGINE_UNDER_EVALUATION");
    expect(job.error?.retryable).toBe(false);
  });

  it("handles network failure and raises typed retryable ApiError", async () => {
    globalThis.fetch = vi.fn().mockRejectedValue(new Error("Failed to fetch"));

    await expect(client.getHealth()).rejects.toThrow(ApiError);
    try {
      await client.getHealth();
    } catch (err) {
      const apiErr = err as ApiError;
      expect(apiErr.code).toBe("NETWORK_ERROR");
      expect(apiErr.retryable).toBe(true);
      expect(apiErr.status).toBe(0);
    }
  });
});
