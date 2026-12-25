import { describe, it, expect, vi, beforeEach } from "vitest";
import { apiClient } from "../lib/api/client";
import type {
  CompressionResponse,
  PdfAConversionResponse,
  AccessibilityInspectionResponse,
  OptimizationAnalysisResponse,
} from "../lib/api/types";

describe("Phase 13: Advanced PDF Optimization, Archiving & Accessibility Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("calls compressPdf endpoint and receives valid CompressionResponse", async () => {
    const mockResponse: CompressionResponse = {
      outputFileId: "550e8400-e29b-41d4-a716-446655440000",
      filename: "test_doc_compressed.pdf",
      report: {
        originalSizeBytes: 50000,
        optimizedSizeBytes: 32000,
        bytesSaved: 18000,
        percentChange: -36.0,
        compressionProfile: "recommended",
        operationsApplied: ["Applied Recommended profile", "Purged 3 orphan objects"],
        qualityWarnings: [],
        hasSignatures: false,
        signatureWarning: null,
        isValidated: true,
      },
    };

    vi.spyOn(global, "fetch").mockResolvedValueOnce({
      ok: true,
      status: 200,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => mockResponse,
    } as unknown as Response);

    const res = await apiClient.compressPdf("mock-file-id", {
      profile: "recommended",
      compressionLevel: 9,
    });

    expect(res.outputFileId).toBe(mockResponse.outputFileId);
    expect(res.report.compressionProfile).toBe("recommended");
    expect(res.report.bytesSaved).toBe(18000);
    expect(res.report.percentChange).toBe(-36.0);
    expect(res.report.isValidated).toBe(true);
  });

  it("calls convertPdfA endpoint and validates standards response", async () => {
    const mockResponse: PdfAConversionResponse = {
      outputFileId: "660e8400-e29b-41d4-a716-446655440000",
      filename: "archival_pdfa.pdf",
      conformanceLevel: "PDF/A-1b",
      validation: {
        conformanceLevel: "PDF/A-1b",
        isCompliant: true,
        status: "PASSED",
        checks: [
          {
            rule: "ISO 19005 §6.1.2",
            description: "Header & trailer syntax",
            passed: true,
            severity: "ERROR",
            message: "Valid %PDF- and %%EOF",
          },
          {
            rule: "ISO 19005 §6.2.2",
            description: "OutputIntents dictionary",
            passed: true,
            severity: "ERROR",
            message: "OutputIntent /GTS_PDFA1 present",
          },
        ],
        warnings: [],
        unsupportedFeatures: [],
      },
      warnings: [],
    };

    vi.spyOn(global, "fetch").mockResolvedValueOnce({
      ok: true,
      status: 200,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => mockResponse,
    } as unknown as Response);

    const res = await apiClient.convertPdfA("mock-file-id", "PDF/A-1b");

    expect(res.conformanceLevel).toBe("PDF/A-1b");
    expect(res.validation.isCompliant).toBe(true);
    expect(res.validation.status).toBe("PASSED");
    expect(res.validation.checks.length).toBe(2);
  });

  it("calls inspectAccessibility and parses findings and score", async () => {
    const mockResponse: AccessibilityInspectionResponse = {
      fileId: "770e8400-e29b-41d4-a716-446655440000",
      isTagged: true,
      hasTitle: true,
      title: "Annual Sustainability Report",
      hasLanguage: true,
      language: "en-US",
      headingCount: 4,
      imageCount: 2,
      imagesWithAltText: 2,
      formFieldCount: 0,
      formFieldsWithLabels: 0,
      hasLogicalStructure: true,
      overallScore: 90,
      complianceEstimate: "Substantially compliant",
      findings: [
        {
          id: "ACC-TAGS-001",
          category: "Structure",
          severity: "info",
          message: "Document is Tagged PDF",
          remediation: "Maintain structure",
        },
      ],
      disclaimer: "Heuristic audit disclaimer",
    };

    vi.spyOn(global, "fetch").mockResolvedValueOnce({
      ok: true,
      status: 200,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => mockResponse,
    } as unknown as Response);

    const res = await apiClient.inspectAccessibility("mock-file-id");

    expect(res.isTagged).toBe(true);
    expect(res.overallScore).toBe(90);
    expect(res.complianceEstimate).toBe("Substantially compliant");
    expect(res.findings.length).toBe(1);
  });

  it("calls analyzeOptimization and parses opportunities", async () => {
    const mockResponse: OptimizationAnalysisResponse = {
      fileId: "880e8400-e29b-41d4-a716-446655440000",
      fileSizeBytes: 204800,
      pageCount: 3,
      imageCount: 4,
      estimatedImageBytes: 150000,
      fontCount: 2,
      embeddedFontCount: 2,
      streamCount: 8,
      uncompressedStreamCount: 2,
      metadataBytes: 1200,
      orphanObjectCount: 1,
      hasSignatures: false,
      signatureCount: 0,
      opportunities: [
        {
          category: "Streams",
          impact: "Medium",
          estimatedSavingsBytes: 4096,
          description: "Found 2 uncompressed stream(s)",
          recommendation: "Compress with Flate deflate",
        },
      ],
      summary: "Document can be optimized by ~4 KB.",
    };

    vi.spyOn(global, "fetch").mockResolvedValueOnce({
      ok: true,
      status: 200,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => mockResponse,
    } as unknown as Response);

    const res = await apiClient.analyzeOptimization("mock-file-id");

    expect(res.pageCount).toBe(3);
    expect(res.opportunities.length).toBe(1);
    expect(res.opportunities[0].category).toBe("Streams");
  });
});
