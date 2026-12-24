import { describe, it, expect } from "vitest";
import {
  JobRequestSchema,
  JobResponseSchema,
  JobResultResponseSchema,
  JobStatusSchema,
} from "../lib/schemas/job";
import {
  ToolSummarySchema,
  ToolListResponseSchema,
  ErrorResponseSchema,
  HealthResponseSchema,
} from "../lib/schemas/catalog";
import toolCatalogData from "../../contracts/tool-catalog.json";

describe("Cross-Platform Product Contracts Validation (Website)", () => {
  describe("Job Lifecycle States", () => {
    it("validates all 6 canonical states plus 2 backward-compatibility aliases", () => {
      const canonicalStates = [
        "queued",
        "processing",
        "succeeded",
        "failed",
        "cancelled",
        "expired",
        "pending",
        "completed",
      ];
      for (const st of canonicalStates) {
        const res = JobStatusSchema.safeParse(st);
        expect(res.success).toBe(true);
      }
    });

    it("rejects unknown job statuses", () => {
      const res = JobStatusSchema.safeParse("non_existent_status");
      expect(res.success).toBe(false);
    });

    it("validates JobRequest schema with valid payload", () => {
      const payload = {
        toolId: "merge-pdf",
        parameters: { outputName: "combined.pdf" },
        files: [
          {
            fileId: "123e4567-e89b-12d3-a456-426614174000",
            filename: "part1.pdf",
            sizeBytes: 1024,
            contentType: "application/pdf",
          },
        ],
      };
      const res = JobRequestSchema.safeParse(payload);
      expect(res.success).toBe(true);
    });

    it("validates JobResponse with retryable error and correlation ID", () => {
      const payload = {
        jobId: "123e4567-e89b-12d3-a456-426614174000",
        toolId: "merge-pdf",
        status: "failed",
        progressPercent: 50,
        createdAt: new Date().toISOString(),
        error: {
          code: "TIMEOUT",
          message: "Operation timed out during engine processing",
          retryable: true,
          correlationId: "req-9876",
        },
      };

      const res = JobResponseSchema.safeParse(payload);
      expect(res.success).toBe(true);
      if (res.success) {
        expect(res.data.error?.retryable).toBe(true);
        expect(res.data.error?.correlationId).toBe("req-9876");
      }
    });

    it("validates JobResultResponse for succeeded job retrieval", () => {
      const payload = {
        jobId: "123e4567-e89b-12d3-a456-426614174000",
        status: "succeeded",
        result: {
          outputFileId: "223e4567-e89b-12d3-a456-426614174002",
          filename: "merged.pdf",
          sizeBytes: 4096,
          downloadUrl: "/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000/result",
          mimeType: "application/pdf",
          expiresAt: new Date(Date.now() + 3600000).toISOString(),
        },
      };

      const res = JobResultResponseSchema.safeParse(payload);
      expect(res.success).toBe(true);
    });
  });

  describe("Canonical 33 Tools Catalog Schema Validation", () => {
    it("verifies the canonical catalog contains exactly 33 tools", () => {
      expect(toolCatalogData.tools).toHaveLength(33);
    });

    it("validates all tools against ToolSummarySchema", () => {
      const expectedCategories = new Set([
        "organize",
        "optimize",
        "convert-to-pdf",
        "convert-from-pdf",
        "edit",
        "security",
        "scan",
        "ai",
      ]);

      const seenIds = new Set<string>();
      const seenRoutes = new Set<string>();

      for (const tool of toolCatalogData.tools) {
        // ID format check
        expect(tool.id).toMatch(/^[a-z0-9-]+$/);
        expect(seenIds.has(tool.id)).toBe(false);
        seenIds.add(tool.id);

        // Route uniqueness check
        expect(tool.route).toMatch(/^\/tools\/[a-z0-9-]+$/);
        expect(seenRoutes.has(tool.route)).toBe(false);
        seenRoutes.add(tool.route);

        // Category validation
        expect(expectedCategories.has(tool.category)).toBe(true);

        // Schema validation
        const parsed = ToolSummarySchema.safeParse(tool);
        expect(parsed.success).toBe(true);
      }

      expect(seenIds.size).toBe(33);
      expect(seenRoutes.size).toBe(33);
    });

    it("validates ToolListResponse schema with catalog data", () => {
      const payload = {
        count: toolCatalogData.tools.length,
        tools: toolCatalogData.tools,
      };
      const res = ToolListResponseSchema.safeParse(payload);
      expect(res.success).toBe(true);
    });

    it("verifies only implemented tools are marked available and rest remain planned", () => {
      const implementedToolIds = new Set([
        "merge-pdf",
        "split-pdf",
        "remove-pages",
        "extract-pages",
        "organize-pages",
        "rotate-pdf",
        "page-numbers",
        "watermark",
        "crop-pdf",
        "jpg-to-pdf",
        "pdf-to-jpg",
        "compress-pdf",
        "scan-to-pdf",
        "repair-pdf",
        "unlock-pdf",
        "protect-pdf",
        "redact-pdf",
        "ocr-pdf",
        "edit-pdf",
        "pdf-forms",
        "sign-pdf",
        "compare-pdf",
        "pdf-to-pdfa",
        "word-to-pdf",
        "powerpoint-to-pdf",
        "excel-to-pdf",
        "pdf-to-word",
        "pdf-to-powerpoint",
        "pdf-to-excel",
      ]);

      for (const tool of toolCatalogData.tools) {
        if (implementedToolIds.has(tool.id)) {
          expect(tool.status).toBe("available");
          expect(tool.availability).toBe("available");
        } else {
          expect(tool.status).not.toBe("available");
          expect(tool.availability).not.toBe("available");
        }
      }
    });
  });

  describe("Health & Error Response Contracts", () => {
    it("validates standard HealthResponse", () => {
      const health = {
        status: "healthy",
        version: "1.0.0",
        timestamp: new Date().toISOString(),
        engines: {
          baseline: "available",
          pikepdf: "under_evaluation",
        },
      };
      const res = HealthResponseSchema.safeParse(health);
      expect(res.success).toBe(true);
    });

    it("validates structured ErrorResponse schema", () => {
      const error = {
        code: "INVALID_PARAMETERS",
        message: "Page range '99-105' is out of bounds",
        details: { requestedRange: "99-105", totalPages: 10 },
        correlationId: "req-abc-123",
        retryable: false,
      };
      const res = ErrorResponseSchema.safeParse(error);
      expect(res.success).toBe(true);
    });
  });
});
