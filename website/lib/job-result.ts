import { JobResult } from "./schemas/job";

type Row = { label: string; value: string };

/** Notes of the server about the result, such as pages that became images. */
export function resultWarnings(result: JobResult): string[] {
  const warnings = result.metadata?.warnings;
  return Array.isArray(warnings) ? warnings.filter((w): w is string => typeof w === "string") : [];
}

/** Facts about the result that the server measured. */
export function describeResult(toolId: string, result: JobResult): Row[] {
  const data = result.metadata ?? {};
  const rows: Row[] = [];
  const add = (label: string, key: string, suffix = "") => {
    const value = data[key];
    if (typeof value === "number" || typeof value === "string") {
      rows.push({ label, value: `${value}${suffix}` });
    }
  };
  if (toolId === "compress-pdf" && typeof data.percentChange === "number") {
    rows.push({
      label: "Saved",
      value: data.reduced === false ? "Nothing. This is your original file." : `${-data.percentChange}%`,
    });
  } else if (toolId === "compare-pdf") {
    add("Similarity", "overallSimilarityPercent", "%");
    add("Changed pages", "modifiedPagesCount");
    add("Added pages", "addedPagesCount");
    add("Removed pages", "removedPagesCount");
  } else if (toolId === "redact-pdf") {
    add("Places removed", "redactionsApplied");
  } else if (toolId === "ocr-pdf") {
    add("Words recognized", "wordCount");
  } else if (toolId === "protect-pdf") {
    add("Encryption", "algorithm");
  } else if (toolId === "pdf-to-pdfa") {
    add("Checked level", "conformanceLevel");
  }
  if (toolId !== "compare-pdf") add("Pages", "pageCount");
  return rows;
}
