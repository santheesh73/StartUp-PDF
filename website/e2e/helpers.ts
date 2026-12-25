import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { expect, Page, test } from "@playwright/test";

const FIXTURES = path.resolve(__dirname, "../../backend/tests/fixtures/real/files");
export const fixture = (name: string) => path.join(FIXTURES, name);
export const PASSWORD = "Correct-horse-9";

export interface Inspected {
  entries: string[];
  /** The text of a Word document, or the cells of a workbook. */
  office: string;
  locked: boolean;
  problems: string[];
  texts: string[];
  dark: number[];
  boxes: number[][];
  rotations: number[];
  fields: Record<string, [string, string]>;
  pdfa: string;
  revision: number | null;
  /** Which of the given words are anywhere in the decompressed file. */
  found: string[];
}

export function inspect(file: string, password = "", words: string[] = []): Inspected {
  const script = path.join(__dirname, "inspect_result.py");
  const output = execFileSync(process.env.PYTHON ?? "python", [script, file, password, ...words]);
  return JSON.parse(output.toString());
}

/** A Word, PowerPoint or Excel document, or a PDF with a table, made by the Office libraries. */
export function office(kind: "docx" | "pptx" | "xlsx" | "table.pdf"): string {
  const target = test.info().outputPath(kind === "table.pdf" ? kind : `document.${kind}`);
  execFileSync(process.env.PYTHON ?? "python", [
    path.join(__dirname, "make_document.py"), kind, target,
  ]);
  return target;
}

/** Create an account in the browser and end on the page of the tool. */
export async function signUpFor(page: Page, toolId: string): Promise<string> {
  const email = `e2e-${crypto.randomUUID()}@example.com`;
  await page.goto(`/sign-up?next=${encodeURIComponent(`/tools/${toolId}`)}`);
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByLabel("Repeat the password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create an account" }).click();
  await expect(page).toHaveURL(new RegExp(`/tools/${toolId}$`));
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  return email;
}

export async function choose(page: Page, ...files: string[]) {
  await page.locator('input[type="file"][aria-labelledby="file-selector-label"]').setInputFiles(files);
  await expect(page.getByTestId("chosen-file")).toHaveCount(files.length);
}

/** Start the tool, wait for the result and download it. */
export async function processAndDownload(page: Page): Promise<string> {
  await page.getByRole("button", { name: /^Start / }).click();
  await expect(page.getByTestId("job-result").or(page.locator("[data-error-code]"))).toBeVisible();
  await expect(page.locator("[data-error-code]")).toHaveCount(0, { timeout: 1000 });
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download", exact: true }).click(),
  ]);
  const target = test.info().outputPath(download.suggestedFilename());
  await download.saveAs(target);
  expect(fs.statSync(target).size).toBeGreaterThan(0);
  return target;
}
