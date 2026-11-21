import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { StartupPdfApiClient } from "../lib/api";
import {
  DocumentInspectionResponseSchema,
  DocumentValidationResponseSchema,
  FormInspectionResponseSchema,
  MetadataUpdateResponseSchema,
  EditingCapabilitiesResponseSchema,
} from "../lib/schemas/document";
import { ONLINE_VERIFIED_TOOLS, MOBILE_OFFLINE_TOOLS, getToolById } from "../lib/catalog";

describe("Phase 11: PDF Editing, Forms & Document Intelligence Tests", () => {
  let client: StartupPdfApiClient;
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    client = new StartupPdfApiClient({ baseUrl: "https://api.startup-pdf.test/api/v1" });
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  describe("Catalog & Engine Parity", () => {
    it("recognizes edit-pdf and pdf-forms as online verified and mobile offline", () => {
      expect(ONLINE_VERIFIED_TOOLS.has("edit-pdf")).toBe(true);
      expect(ONLINE_VERIFIED_TOOLS.has("pdf-forms")).toBe(true);
      expect(MOBILE_OFFLINE_TOOLS.has("edit-pdf")).toBe(true);
      expect(MOBILE_OFFLINE_TOOLS.has("pdf-forms")).toBe(true);

      const editTool = getToolById("edit-pdf");
      expect(editTool).toBeDefined();
      expect(editTool?.isOnlineSupported).toBe(true);
      expect(editTool?.isMobileSupported).toBe(true);

      const formTool = getToolById("pdf-forms");
      expect(formTool).toBeDefined();
      expect(formTool?.isOnlineSupported).toBe(true);
      expect(formTool?.isMobileSupported).toBe(true);
    });
  });

  describe("Document Intelligence API Endpoints", () => {
    const fileId = "123e4567-e89b-12d3-a456-426614174000";

    it("inspects document structure and validates schema", async () => {
      const mockInspection = {
        fileId,
        pdfVersion: "1.7",
        fileSizeBytes: 10480,
        pageCount: 2,
        isEncrypted: false,
        metadata: { Title: "Annual Report", Author: "Acme Corp" },
        embeddedFonts: ["Helvetica", "Times-Roman"],
        embeddedImageCount: 3,
        annotationCount: 1,
        annotationsSummary: [{ subtype: "Highlight", page: 1 }],
        hasAcroForm: true,
        hasXfa: false,
        formFieldCount: 4,
        hasExtractableText: true,
        scannedPagesCount: 0,
        needsOcr: false,
        pages: [
          {
            pageNumber: 1,
            width: 612,
            height: 792,
            effectiveWidth: 612,
            effectiveHeight: 792,
            rotation: 0,
            hasExtractableText: true,
            estimatedTextCharacters: 420,
            estimatedTextLines: 25,
            imageCount: 1,
            hasImages: true,
            annotationCount: 1,
            formFieldCount: 2,
            appearsScanned: false,
            needsOcr: false,
            analysisMethod: { text: "operator_scan", scanned: "heuristic" },
          },
          {
            pageNumber: 2,
            width: 612,
            height: 792,
            effectiveWidth: 612,
            effectiveHeight: 792,
            rotation: 0,
            hasExtractableText: true,
            estimatedTextCharacters: 650,
            estimatedTextLines: 40,
            imageCount: 2,
            hasImages: true,
            annotationCount: 0,
            formFieldCount: 2,
            appearsScanned: false,
            needsOcr: false,
            analysisMethod: { text: "operator_scan", scanned: "heuristic" },
          },
        ],
        warnings: [],
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockInspection,
      });

      const res = await client.inspectDocument(fileId);
      expect(res.fileId).toBe(fileId);
      expect(res.pageCount).toBe(2);
      expect(res.hasAcroForm).toBe(true);
      expect(res.pages).toHaveLength(2);

      // Verify zod parser validates structure
      expect(() => DocumentInspectionResponseSchema.parse(mockInspection)).not.toThrow();
    });

    it("validates document integrity and conformance", async () => {
      const mockValidation = {
        fileId,
        isValid: true,
        validationScope: "ISO_32000_1_Structural_Sanity",
        pageCount: 1,
        fileSizeBytes: 4096,
        isEncrypted: false,
        hasAcroForm: false,
        formFieldCount: 0,
        annotationCount: 0,
        checks: [
          { name: "non_empty_file", passed: true, message: "File contains 4096 bytes" },
          { name: "pdf_header", passed: true, message: "Valid header %PDF-1.7" },
          { name: "structure_parse", passed: true, message: "Objects parsed cleanly" },
          { name: "page_enumeration", passed: true, message: "Enumerated 1 pages" },
          { name: "page_dimensions", passed: true, message: "All pages have positive dimensions" },
          { name: "eof_marker", passed: true, message: "Standard %%EOF marker detected" },
        ],
        errors: [],
        warnings: [],
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockValidation,
      });

      const res = await client.validateDocument(fileId);
      expect(res.isValid).toBe(true);
      expect(res.checks).toHaveLength(6);
      expect(res.checks.every((c) => c.passed)).toBe(true);

      expect(() => DocumentValidationResponseSchema.parse(mockValidation)).not.toThrow();
    });

    it("inspects AcroForm interactive fields and flags XFA forms", async () => {
      const mockForms = {
        fileId,
        hasAcroForm: true,
        hasXfa: false,
        pageCount: 1,
        fieldCount: 3,
        fields: [
          {
            name: "fullName",
            fieldType: "Tx",
            value: "Jane Smith",
            defaultValue: "",
            readOnly: false,
            required: true,
            multiline: false,
            options: [],
            page: 1,
            rect: [100, 700, 300, 720],
            objectId: 12,
          },
          {
            name: "agreeTerms",
            fieldType: "Btn",
            value: true,
            defaultValue: false,
            readOnly: false,
            required: true,
            multiline: false,
            options: [],
            page: 1,
            rect: [100, 650, 120, 670],
            objectId: 13,
          },
          {
            name: "country",
            fieldType: "Ch",
            value: "US",
            defaultValue: "US",
            readOnly: false,
            required: false,
            multiline: false,
            options: ["US", "CA", "UK", "AU"],
            page: 1,
            rect: [100, 600, 250, 620],
            objectId: 14,
          },
        ],
        warnings: [],
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockForms,
      });

      const res = await client.inspectForms(fileId);
      expect(res.hasAcroForm).toBe(true);
      expect(res.fieldCount).toBe(3);
      expect(res.fields[0].fieldType).toBe("Tx");
      expect(res.fields[1].fieldType).toBe("Btn");
      expect(res.fields[2].options).toContain("US");

      expect(() => FormInspectionResponseSchema.parse(mockForms)).not.toThrow();
    });

    it("updates document metadata dictionary non-destructively", async () => {
      const mockMetaRes = {
        outputFileId: "123e4567-e89b-12d3-a456-426614174099",
        filename: "metadata_updated.pdf",
        downloadUrl: "/api/v1/jobs/123e4567-e89b-12d3-a456-426614174099/download",
        pageCount: 1,
        previousMetadata: { Title: "Old Title" },
        updatedMetadata: {
          Title: "New Q3 Report",
          Author: "Finance Team",
          Subject: "Q3 Summary",
          Keywords: "finance, q3",
        },
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockMetaRes,
      });

      const res = await client.updateMetadata({
        fileId,
        title: "New Q3 Report",
        author: "Finance Team",
        subject: "Q3 Summary",
        keywords: "finance, q3",
      });

      expect(res.updatedMetadata.Title).toBe("New Q3 Report");
      expect(res.downloadUrl).toContain("download");
      expect(() => MetadataUpdateResponseSchema.parse(mockMetaRes)).not.toThrow();
    });

    it("assesses editing capabilities and clarifies reflow limitations", async () => {
      const mockCapabilities = {
        pageNumber: 1,
        hasExtractableText: true,
        appearsScanned: false,
        nativeTextReflowSupported: false,
        nativeExactTextReplaceSupported: true,
        overlayEditingSupported: true,
        limitationNote:
          "PDFs store text as positioned glyph drawing commands rather than reflowable paragraphs.",
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockCapabilities,
      });

      const res = await client.getEditingCapabilities(fileId, 1);
      expect(res.nativeTextReflowSupported).toBe(false);
      expect(res.overlayEditingSupported).toBe(true);
      expect(res.limitationNote).toBeDefined();

      expect(() => EditingCapabilitiesResponseSchema.parse(mockCapabilities)).not.toThrow();
    });
  });
});
