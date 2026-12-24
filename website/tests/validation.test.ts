import { describe, it, expect } from "vitest";
import {
  validatePdfFile,
  isPdfSignatureValid,
  sanitizeFilename,
  parsePageRanges,
  validateRotationParameters,
  MAX_UPLOAD_SIZE_BYTES,
} from "../lib/validation";

describe("Client-Side Validation Utilities", () => {
  describe("validatePdfFile", () => {
    it("accepts a valid PDF blob under 50MB with application/pdf MIME", () => {
      const blob = new Blob(["%PDF-1.7 dummy content %%EOF"], { type: "application/pdf" });
      const result = validatePdfFile(blob, { filename: "report.pdf" });
      expect(result.valid).toBe(true);
      expect(result.error).toBeUndefined();
    });

    it("rejects an empty file (0 bytes)", () => {
      const blob = new Blob([], { type: "application/pdf" });
      const result = validatePdfFile(blob, { filename: "empty.pdf" });
      expect(result.valid).toBe(false);
      expect(result.error).toContain("empty (0 bytes)");
    });

    it("rejects a file exceeding the 50MB limit", () => {
      // Mock a Blob with size > 50MB
      const mockBlob = {
        size: 51 * 1024 * 1024,
        type: "application/pdf",
      } as unknown as Blob;

      const result = validatePdfFile(mockBlob, {
        maxSizeBytes: MAX_UPLOAD_SIZE_BYTES,
        filename: "large.pdf",
      });
      expect(result.valid).toBe(false);
      expect(result.error).toContain("exceeds the server limit");
    });

    it("rejects non-PDF filenames", () => {
      const blob = new Blob(["content"], { type: "application/pdf" });
      const result = validatePdfFile(blob, { filename: "image.png" });
      expect(result.valid).toBe(false);
      expect(result.error).toContain("Only .pdf documents are supported");
    });

    it("rejects invalid MIME types", () => {
      const blob = new Blob(["content"], { type: "application/zip" });
      const result = validatePdfFile(blob, { filename: "archive.pdf" });
      expect(result.valid).toBe(false);
      expect(result.error).toContain("Invalid MIME type");
    });
  });

  describe("isPdfSignatureValid", () => {
    it("detects valid %PDF- magic bytes at beginning of buffer", () => {
      const encoder = new TextEncoder();
      const bytes = encoder.encode("%PDF-1.7\n1 0 obj\n<<>>\nendobj\n");
      expect(isPdfSignatureValid(bytes)).toBe(true);
    });

    it("detects %PDF- magic bytes offset within first 1024 bytes (e.g. UTF-8 BOM or header comment)", () => {
      const encoder = new TextEncoder();
      const leadingGarbage = " ".repeat(32);
      const bytes = encoder.encode(`${leadingGarbage}%PDF-1.4\n`);
      expect(isPdfSignatureValid(bytes)).toBe(true);
    });

    it("rejects non-PDF files (e.g. PNG, JPEG, ZIP, plain text)", () => {
      const encoder = new TextEncoder();
      const pngHeader = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
      expect(isPdfSignatureValid(pngHeader)).toBe(false);

      const textBytes = encoder.encode("Hello world this is not a PDF");
      expect(isPdfSignatureValid(textBytes)).toBe(false);

      const emptyBytes = new Uint8Array(0);
      expect(isPdfSignatureValid(emptyBytes)).toBe(false);
    });
  });

  describe("sanitizeFilename", () => {
    it("neutralizes path traversal sequences", () => {
      expect(sanitizeFilename("../../etc/passwd.pdf")).toBe("passwd.pdf");
      expect(sanitizeFilename("..\\..\\windows\\system32\\calc.pdf")).toBe("calc.pdf");
      expect(sanitizeFilename("../../../secret.pdf")).toBe("secret.pdf");
    });

    it("removes control characters and Windows reserved characters", () => {
      expect(sanitizeFilename("test\x00\x1f<name>*.pdf")).toBe("test_name__.pdf");
      expect(sanitizeFilename("doc:foo?bar.pdf")).toBe("doc_foo_bar.pdf");
    });

    it("appends .pdf if extension is missing", () => {
      expect(sanitizeFilename("my_document")).toBe("my_document.pdf");
    });

    it("keeps the extension of converted Office documents", () => {
      expect(sanitizeFilename("report_processed.docx")).toBe("report_processed.docx");
      expect(sanitizeFilename("a.xlsx")).toBe("a.xlsx");
      expect(sanitizeFilename("a.PPTX")).toBe("a.PPTX");
      expect(sanitizeFilename("a.exe")).toBe("a.exe.pdf");
    });

    it("falls back to default if filename becomes empty", () => {
      expect(sanitizeFilename("")).toBe("document_processed.pdf");
      expect(sanitizeFilename("..")).toBe("document_processed.pdf");
      expect(sanitizeFilename("   ")).toBe("document_processed.pdf");
    });
  });

  describe("parsePageRanges", () => {
    it("handles 'all' or empty input as undefined pages subset", () => {
      expect(parsePageRanges("all")).toEqual({ valid: true, pages: undefined });
      expect(parsePageRanges("ALL")).toEqual({ valid: true, pages: undefined });
      expect(parsePageRanges("   ")).toEqual({ valid: true, pages: undefined });
    });

    it("parses single pages and comma-separated lists", () => {
      const res = parsePageRanges("1, 3, 5");
      expect(res.valid).toBe(true);
      expect(res.pages).toEqual([1, 3, 5]);
    });

    it("expands ranges and deduplicates sorted page numbers", () => {
      const res = parsePageRanges("1, 4-6, 3, 5");
      expect(res.valid).toBe(true);
      expect(res.pages).toEqual([1, 3, 4, 5, 6]);
    });

    it("rejects inverted ranges like 5-3", () => {
      const res = parsePageRanges("1, 5-3");
      expect(res.valid).toBe(false);
      expect(res.error).toContain("Invalid page range expression");
    });

    it("rejects non-numeric tokens and 0-based page numbers", () => {
      expect(parsePageRanges("0, 1").valid).toBe(false);
      expect(parsePageRanges("1, foo").valid).toBe(false);
      expect(parsePageRanges("-2").valid).toBe(false);
    });

    it("enforces maxPages boundary if provided", () => {
      const withinLimit = parsePageRanges("1-5", 10);
      expect(withinLimit.valid).toBe(true);

      const exceeded = parsePageRanges("1-15", 10);
      expect(exceeded.valid).toBe(false);
      expect(exceeded.error).toContain("exceeds document total of 10 pages");
    });
  });

  describe("validateRotationParameters", () => {
    it("validates standard 90, 180, and 270 degree rotations", () => {
      expect(validateRotationParameters({ angle: 90 }).valid).toBe(true);
      expect(validateRotationParameters({ angle: 180 }).valid).toBe(true);
      expect(validateRotationParameters({ angle: 270 }).valid).toBe(true);
    });

    it("normalizes negative or 360-degree angles", () => {
      const res360 = validateRotationParameters({ angle: 360 });
      expect(res360.valid).toBe(true);
      expect(res360.angle).toBe(0);

      const resNeg90 = validateRotationParameters({ angle: -90 });
      expect(resNeg90.valid).toBe(true);
      expect(resNeg90.angle).toBe(270);
    });

    it("rejects angles that are not multiples of 90 degrees", () => {
      expect(validateRotationParameters({ angle: 45 }).valid).toBe(false);
      expect(validateRotationParameters({ angle: 123 }).valid).toBe(false);
      expect(validateRotationParameters({ angle: "invalid" }).valid).toBe(false);
    });

    it("validates page range string inside parameters", () => {
      const res = validateRotationParameters({ angle: 90, pages: "1, 3-4" });
      expect(res.valid).toBe(true);
      expect(res.pages).toEqual([1, 3, 4]);
    });

    it("validates pages as 'all'", () => {
      const res = validateRotationParameters({ angle: 180, pages: "all" });
      expect(res.valid).toBe(true);
      expect(res.pages).toBe("all");
    });
  });
});
