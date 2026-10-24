import { describe, it, expect } from "vitest";
import { validateToolFile, MAX_UPLOAD_SIZE_BYTES } from "../lib/validation";
import { getToolById, isConversionTool } from "../lib/catalog";

describe("Phase 9 Document Conversion Website Suite", () => {
  describe("validateToolFile input format validation", () => {
    it("accepts valid formats for word-to-pdf (.docx, .doc)", () => {
      const docxBlob = new Blob(["PK dummy zip content"], {
        type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      });
      const resDocx = validateToolFile(docxBlob, "word-to-pdf", { filename: "thesis.docx" });
      expect(resDocx.valid).toBe(true);

      const docBlob = new Blob(["binary doc content"]);
      const resDoc = validateToolFile(docBlob, "word-to-pdf", { filename: "legacy.doc" });
      expect(resDoc.valid).toBe(true);
    });

    it("rejects non-Word formats for word-to-pdf", () => {
      const pdfBlob = new Blob(["%PDF-1.7 dummy content"]);
      const res = validateToolFile(pdfBlob, "word-to-pdf", { filename: "report.pdf" });
      expect(res.valid).toBe(false);
      expect(res.error).toContain("Allowed formats for word-to-pdf");
    });

    it("accepts valid formats for powerpoint-to-pdf (.pptx, .ppt)", () => {
      const pptxBlob = new Blob(["PK dummy presentation content"]);
      const res = validateToolFile(pptxBlob, "powerpoint-to-pdf", { filename: "pitch.pptx" });
      expect(res.valid).toBe(true);
    });

    it("rejects non-PowerPoint formats for powerpoint-to-pdf", () => {
      const xlsxBlob = new Blob(["PK spreadsheet"]);
      const res = validateToolFile(xlsxBlob, "powerpoint-to-pdf", { filename: "budget.xlsx" });
      expect(res.valid).toBe(false);
      expect(res.error).toContain("Allowed formats for powerpoint-to-pdf");
    });

    it("accepts valid formats for excel-to-pdf (.xlsx, .xls)", () => {
      const xlsxBlob = new Blob(["PK spreadsheet"]);
      const res = validateToolFile(xlsxBlob, "excel-to-pdf", { filename: "financials.xlsx" });
      expect(res.valid).toBe(true);
    });

    it("rejects non-Excel formats for excel-to-pdf", () => {
      const htmlBlob = new Blob(["<html></html>"]);
      const res = validateToolFile(htmlBlob, "excel-to-pdf", { filename: "index.html" });
      expect(res.valid).toBe(false);
      expect(res.error).toContain("Allowed formats for excel-to-pdf");
    });

    it("accepts valid formats for html-to-pdf (.html, .htm, .zip)", () => {
      const htmlBlob = new Blob(["<h1>Hello World</h1>"], { type: "text/html" });
      const res = validateToolFile(htmlBlob, "html-to-pdf", { filename: "page.html" });
      expect(res.valid).toBe(true);

      const htmBlob = new Blob(["<p>Content</p>"]);
      const resHtm = validateToolFile(htmBlob, "html-to-pdf", { filename: "doc.htm" });
      expect(resHtm.valid).toBe(true);
    });

    it("rejects non-HTML formats for html-to-pdf", () => {
      const pdfBlob = new Blob(["%PDF-1.7"]);
      const res = validateToolFile(pdfBlob, "html-to-pdf", { filename: "doc.pdf" });
      expect(res.valid).toBe(false);
      expect(res.error).toContain("Allowed formats for html-to-pdf");
    });

    it("accepts multi-format image files for jpg-to-pdf", () => {
      for (const ext of [".jpg", ".jpeg", ".png", ".webp", ".bmp"]) {
        const imgBlob = new Blob(["fake image data"]);
        const res = validateToolFile(imgBlob, "jpg-to-pdf", { filename: `photo${ext}` });
        expect(res.valid).toBe(true);
      }
    });

    it("requires .pdf inputs for PDF-to-* conversion tools", () => {
      const pdfTools = [
        "pdf-to-word",
        "pdf-to-excel",
        "pdf-to-powerpoint",
        "pdf-to-markdown",
        "pdf-to-pdfa",
      ];

      for (const toolId of pdfTools) {
        const validPdf = new Blob(["%PDF-1.7 sample %%EOF"], { type: "application/pdf" });
        const validRes = validateToolFile(validPdf, toolId, { filename: "input.pdf" });
        expect(validRes.valid).toBe(true);

        const invalidDocx = new Blob(["PK fake docx"]);
        const invalidRes = validateToolFile(invalidDocx, toolId, { filename: "input.docx" });
        expect(invalidRes.valid).toBe(false);
      }
    });

    it("rejects empty files regardless of toolId", () => {
      const emptyBlob = new Blob([]);
      const res = validateToolFile(emptyBlob, "word-to-pdf", { filename: "empty.docx" });
      expect(res.valid).toBe(false);
      expect(res.error).toContain("empty (0 bytes)");
    });

    it("accepts uppercase and mixed-case extensions across conversion tools", () => {
      const cases: [string, string][] = [
        ["word-to-pdf", "DOCUMENT.DOCX"],
        ["powerpoint-to-pdf", "SLIDES.PPTX"],
        ["excel-to-pdf", "FINANCIALS.XLSX"],
        ["html-to-pdf", "INDEX.HTML"],
        ["jpg-to-pdf", "PHOTO.JPG"],
        ["pdf-to-word", "CONTRACT.PDF"],
        ["pdf-to-excel", "SHEET.PDF"],
      ];

      for (const [toolId, filename] of cases) {
        const blob = new Blob(["dummy payload"]);
        const res = validateToolFile(blob, toolId, { filename });
        expect(res.valid, `Expected ${filename} to be valid for ${toolId}`).toBe(true);
      }
    });

    it("rejects files exceeding max size limit", () => {
      const largeBlob = {
        size: 51 * 1024 * 1024,
        type: "application/octet-stream",
      } as unknown as Blob;
      const res = validateToolFile(largeBlob, "word-to-pdf", {
        maxSizeBytes: MAX_UPLOAD_SIZE_BYTES,
        filename: "huge.docx",
      });
      expect(res.valid).toBe(false);
      expect(res.error).toContain("exceeds the server limit");
    });
  });

  describe("Conversion Catalog Capabilities", () => {
    it("ensures all 10 Phase 9 conversion tools are registered and queryable", () => {
      const targetTools = [
        "jpg-to-pdf",
        "word-to-pdf",
        "powerpoint-to-pdf",
        "excel-to-pdf",
        "html-to-pdf",
        "pdf-to-word",
        "pdf-to-powerpoint",
        "pdf-to-excel",
        "pdf-to-markdown",
        "pdf-to-pdfa",
      ];

      for (const toolId of targetTools) {
        const tool = getToolById(toolId);
        expect(tool).toBeDefined();
        expect(tool?.id).toBe(toolId);
        expect(isConversionTool(toolId)).toBe(true);
      }
    });

    it("verifies accurate category assignment for conversion tools", () => {
      const toPdf = ["jpg-to-pdf", "word-to-pdf", "powerpoint-to-pdf", "excel-to-pdf", "html-to-pdf"];
      for (const id of toPdf) {
        const tool = getToolById(id);
        expect(tool?.category).toBe("convert-to-pdf");
      }

      const fromPdf = ["pdf-to-word", "pdf-to-powerpoint", "pdf-to-excel", "pdf-to-markdown"];
      for (const id of fromPdf) {
        const tool = getToolById(id);
        expect(tool?.category).toBe("convert-from-pdf");
      }

      const pdfa = getToolById("pdf-to-pdfa");
      expect(pdfa?.category).toBe("security");
    });
  });
});
