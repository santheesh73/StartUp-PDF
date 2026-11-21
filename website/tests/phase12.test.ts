import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { StartupPdfApiClient } from "../lib/api";
import {
  SignatureVerificationResponseSchema,
  DocumentComparisonResponseSchema,
  DocumentSecurityInspectionResponseSchema,
  SignatureResponseSchema,
} from "../lib/schemas/security";
import { ONLINE_VERIFIED_TOOLS, MOBILE_OFFLINE_TOOLS, getToolById } from "../lib/catalog";

describe("Phase 12: Digital Signatures, PDF Comparison & Document Security Tests", () => {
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
    it("recognizes sign-pdf and compare-pdf as online verified and mobile offline", () => {
      expect(ONLINE_VERIFIED_TOOLS.has("sign-pdf")).toBe(true);
      expect(ONLINE_VERIFIED_TOOLS.has("compare-pdf")).toBe(true);
      expect(MOBILE_OFFLINE_TOOLS.has("sign-pdf")).toBe(true);
      expect(MOBILE_OFFLINE_TOOLS.has("compare-pdf")).toBe(true);

      const signTool = getToolById("sign-pdf");
      expect(signTool).toBeDefined();
      expect(signTool?.isOnlineSupported).toBe(true);
      expect(signTool?.isMobileSupported).toBe(true);
      expect(signTool?.category).toBe("security");

      const compareTool = getToolById("compare-pdf");
      expect(compareTool).toBeDefined();
      expect(compareTool?.isOnlineSupported).toBe(true);
      expect(compareTool?.isMobileSupported).toBe(true);
      expect(compareTool?.category).toBe("security");
    });
  });

  describe("Digital Signatures API & Schemas", () => {
    const fileId = "123e4567-e89b-12d3-a456-426614174000";

    it("verifies digital signatures and validates schema", async () => {
      const mockVerification = {
        fileId,
        totalSignatures: 1,
        signatures: [
          {
            signatureId: "sig_1",
            signerName: "Alice Engineer",
            signingTime: "2026-11-21T20:00:00Z",
            reason: "Design Approval",
            location: "Engineering Lab",
            isValid: true,
            isTampered: false,
            certExpired: false,
            certSubject: "CN=Alice Engineer, O=Startup-PDF",
            certIssuer: "CN=Startup-PDF Test CA",
            byteRange: [0, 1024, 2048, 4096],
            totalFileSize: 6144,
            hasPostSignatureModifications: false,
          },
        ],
        hasValidSignatures: true,
        hasTamperedSignatures: false,
        hasExpiredCertificates: false,
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockVerification,
      });

      const result = await client.verifySignatures(fileId);
      const parsed = SignatureVerificationResponseSchema.safeParse(result);
      expect(parsed.success).toBe(true);
      expect(result.totalSignatures).toBe(1);
      expect(result.signatures[0].isValid).toBe(true);
      expect(result.signatures[0].isTampered).toBe(false);
      expect(result.signatures[0].certExpired).toBe(false);
    });

    it("generates ephemeral self-signed test certificate", async () => {
      const mockCert = {
        certPem: "-----BEGIN CERTIFICATE-----\nMIIC...\n-----END CERTIFICATE-----",
        keyPem: "-----BEGIN RSA PRIVATE KEY-----\nMIIE...\n-----END RSA PRIVATE KEY-----",
        commonName: "Test Signer",
        note: "Ephemeral self-signed certificate for local testing",
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockCert,
      });

      const result = await client.generateSelfSignedCert("Test Signer");
      expect(result.commonName).toBe("Test Signer");
      expect(result.certPem).toContain("BEGIN CERTIFICATE");
      expect(result.keyPem).toContain("BEGIN RSA PRIVATE KEY");
    });

    it("signs document with visual and digital options", async () => {
      const mockSignResponse = {
        outputFileId: "223e4567-e89b-12d3-a456-426614174001",
        filename: "signed_document.pdf",
        downloadUrl: "/api/v1/files/download/223e4567-e89b-12d3-a456-426614174001",
        signingMode: "digital" as const,
        isDigitallySigned: true,
        outputSizeBytes: 12450,
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockSignResponse,
      });

      const result = await client.signDocument({
        fileId,
        signerName: "Alice Engineer",
        reason: "Approved Phase 12",
        location: "Startup-PDF Engineering",
        visualSignature: {
          pageNumber: 1,
          x: 100,
          y: 200,
          width: 150,
          height: 50,
          signatureType: "typed",
          signerName: "Alice Engineer",
        },
        certPem: "-----BEGIN CERTIFICATE-----\n...",
        keyPem: "-----BEGIN PRIVATE KEY-----\n...",
      });

      const parsed = SignatureResponseSchema.safeParse(result);
      expect(parsed.success).toBe(true);
      expect(result.outputFileId).toBe("223e4567-e89b-12d3-a456-426614174001");
      expect(result.isDigitallySigned).toBe(true);
    });
  });

  describe("Document Comparison API & Schemas", () => {
    const primaryId = "11111111-1111-1111-1111-111111111111";
    const compId = "22222222-2222-2222-2222-222222222222";
    const reportId = "33333333-3333-3333-3333-333333333333";

    it("compares two PDF documents and validates diff structure", async () => {
      const mockComparison = {
        doc1FileId: primaryId,
        doc2FileId: compId,
        doc1Filename: "original.pdf",
        doc2Filename: "revised.pdf",
        doc1PageCount: 1,
        doc2PageCount: 1,
        doc1SizeBytes: 5000,
        doc2SizeBytes: 5200,
        identicalPagesCount: 0,
        modifiedPagesCount: 1,
        addedPagesCount: 0,
        removedPagesCount: 0,
        overallSimilarityPercent: 94.5,
        pages: [
          {
            pageNumberDoc1: 1,
            pageNumberDoc2: 1,
            status: "modified" as const,
            similarityPercent: 94.5,
            textDifferencesCount: 1,
            textDiffs: [
              {
                diffType: "modified" as const,
                oldText: "Version 1.0",
                newText: "Version 2.0",
                lineIndex: 0,
              },
            ],
            dimensionDiff: {
              hasDimensionChange: false,
              doc1Width: 612.0,
              doc1Height: 792.0,
              doc2Width: 612.0,
              doc2Height: 792.0,
              doc1Rotation: 0,
              doc2Rotation: 0,
              deltaWidth: 0.0,
              deltaHeight: 0.0,
            },
            hasImageCountChange: false,
            doc1ImageCount: 0,
            doc2ImageCount: 0,
          },
        ],
        metadataDiffs: {
          Title: { doc1: "Doc V1", doc2: "Doc V2" },
        },
        summary: "Documents have identical page counts but 1 line modification.",
        reportFileId: reportId,
        reportDownloadUrl: `/api/v1/files/download/${reportId}`,
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockComparison,
      });

      const result = await client.compareDocuments({
        doc1FileId: primaryId,
        doc2FileId: compId,
      });
      const parsed = DocumentComparisonResponseSchema.safeParse(result);
      expect(parsed.success).toBe(true);
      expect(result.overallSimilarityPercent).toBe(94.5);
      expect(result.pages[0].dimensionDiff.hasDimensionChange).toBe(false);
      expect(result.pages[0].textDiffs[0].diffType).toBe("modified");
      expect(result.reportDownloadUrl).toContain(reportId);
    });
  });

  describe("Security Inspection API & Permissions Schemas", () => {
    const fileId = "44444444-4444-4444-4444-444444444444";

    it("inspects document security, permissions bitmask, and active content", async () => {
      const mockSecurityReport = {
        fileId,
        isEncrypted: true,
        encryptionAlgorithm: "AES-256",
        keyLengthBits: 256,
        permissions: {
          canPrint: true,
          canModify: false,
          canCopy: false,
          canAnnotate: false,
          canFillForms: true,
          canExtractAccessibility: true,
          canAssemble: false,
          canPrintHighQuality: true,
        },
        totalSignatures: 0,
        signatures: [],
        activeContent: {
          hasJavascript: false,
          javascriptActionCount: 0,
          hasLaunchActions: false,
          launchActionCount: 0,
          hasEmbeddedFiles: true,
          embeddedFileCount: 1,
          hasExternalUris: true,
          externalUriCount: 2,
          externalUris: ["https://startup-pdf.io", "https://docs.startup-pdf.io"],
          hasOpenAction: false,
        },
        riskIndicators: [
          {
            severity: "low" as const,
            title: "Embedded Files Detected",
            description: "Document contains 1 embedded file attachment.",
          },
        ],
        isSafeVerdict: true,
        summary: "Document is password encrypted with standard restrictions.",
      };

      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => mockSecurityReport,
      });

      const result = await client.inspectDocumentSecurity(fileId);
      const parsed = DocumentSecurityInspectionResponseSchema.safeParse(result);
      expect(parsed.success).toBe(true);
      expect(result.isEncrypted).toBe(true);
      expect(result.permissions.canPrint).toBe(true);
      expect(result.permissions.canCopy).toBe(false);
      expect(result.activeContent.hasJavascript).toBe(false);
      expect(result.activeContent.hasEmbeddedFiles).toBe(true);
      expect(result.isSafeVerdict).toBe(true);
    });
  });
});
