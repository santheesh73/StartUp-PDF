import { describe, it, expect } from "vitest";
import { getOutputFormat, getResultWarnings } from "../lib/job-result";
import { JobResult } from "../lib/schemas/job";

function makeResult(overrides: Partial<JobResult>): JobResult {
  return {
    outputFileId: "223e4567-e89b-12d3-a456-426614174002",
    filename: "report_processed.pdf",
    sizeBytes: 10,
    downloadUrl: "/result",
    ...overrides,
  };
}

describe("Job result presentation", () => {
  it("tells Office outputs apart from PDFs", () => {
    expect(getOutputFormat(makeResult({})).isPdf).toBe(true);
    for (const [filename, label] of [
      ["a_processed.docx", "Word document"],
      ["a_processed.XLSX", "Excel workbook"],
      ["a_processed.pptx", "PowerPoint presentation"],
    ]) {
      expect(getOutputFormat(makeResult({ filename }))).toEqual({ label, isPdf: false });
    }
  });

  it("returns readable warnings and tolerates missing or malformed metadata", () => {
    const warnings = ["ocr_required: Page(s) 1 are scanned.", "Plain note: kept as is.", 5];
    expect(getResultWarnings(makeResult({ metadata: { warnings } }))).toEqual([
      "Page(s) 1 are scanned.",
      "Plain note: kept as is.",
    ]);
    expect(getResultWarnings(makeResult({}))).toEqual([]);
    expect(getResultWarnings(makeResult({ metadata: { warnings: "x" } }))).toEqual([]);
  });
});
