import { describe, it, expect } from "vitest";
import { JobRequestSchema, JobResponseSchema } from "../lib/schemas/job";

describe("Job Schema Validation Contracts", () => {
  it("successfully validates a legitimate JobRequest payload", () => {
    const validPayload = {
      toolId: "merge-pdf",
      parameters: { preserveBookmarks: true },
      files: [
        {
          fileId: "123e4567-e89b-12d3-a456-426614174000",
          filename: "document_a.pdf",
          sizeBytes: 1048576,
          contentType: "application/pdf",
        },
        {
          fileId: "223e4567-e89b-12d3-a456-426614174001",
          filename: "document_b.pdf",
          sizeBytes: 2097152,
          contentType: "application/pdf",
        },
      ],
    };

    const parsed = JobRequestSchema.safeParse(validPayload);
    expect(parsed.success).toBe(true);
    if (parsed.success) {
      expect(parsed.data.files).toHaveLength(2);
      expect(parsed.data.toolId).toBe("merge-pdf");
    }
  });

  it("fails validation when files array is empty", () => {
    const invalidPayload = {
      toolId: "merge-pdf",
      files: [],
    };

    const parsed = JobRequestSchema.safeParse(invalidPayload);
    expect(parsed.success).toBe(false);
  });

  it("fails validation when fileId is not a valid UUID", () => {
    const invalidPayload = {
      toolId: "merge-pdf",
      files: [
        {
          fileId: "invalid-uuid-string",
          filename: "test.pdf",
        },
      ],
    };

    const parsed = JobRequestSchema.safeParse(invalidPayload);
    expect(parsed.success).toBe(false);
  });

  it("validates standard JobResponse structure", () => {
    const validResponse = {
      jobId: "123e4567-e89b-12d3-a456-426614174000",
      toolId: "merge-pdf",
      status: "completed" as const,
      progressPercent: 100,
      createdAt: new Date().toISOString(),
      result: {
        outputFileId: "987e4567-e89b-12d3-a456-426614174099",
        filename: "merged.pdf",
        sizeBytes: 3145728,
        downloadUrl: "/api/v1/files/download/merged.pdf",
      },
    };

    const parsed = JobResponseSchema.safeParse(validResponse);
    expect(parsed.success).toBe(true);
  });
});
