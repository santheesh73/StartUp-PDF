import { JobResult } from "./schemas/job";

const OFFICE_FORMATS: Record<string, string> = {
  ".docx": "Word document",
  ".xlsx": "Excel workbook",
  ".pptx": "PowerPoint presentation",
};

export interface OutputFormat {
  label: string;
  isPdf: boolean;
}

/** Describe the output file, so that Office results are not presented as PDFs. */
export function getOutputFormat(result: JobResult): OutputFormat {
  const extension = result.filename.slice(result.filename.lastIndexOf(".")).toLowerCase();
  const office = OFFICE_FORMATS[extension];
  return office ? { label: office, isPdf: false } : { label: "PDF", isPdf: true };
}

/** Notes from the conversion engine, without their machine-readable "code: " prefix. */
export function getResultWarnings(result: JobResult): string[] {
  const warnings = result.metadata?.warnings;
  if (!Array.isArray(warnings)) return [];
  return warnings
    .filter((warning): warning is string => typeof warning === "string")
    .map((warning) => warning.replace(/^[a-z]+(?:_[a-z]+)*: /, ""));
}
