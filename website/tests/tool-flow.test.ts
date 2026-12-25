import { describe, expect, it } from "vitest";
import catalog from "../../contracts/tool-catalog.json";
import { describeResult, resultWarnings } from "../lib/job-result";
import { safeReturnPath, signInPath } from "../lib/return-path";
import { JobResult } from "../lib/schemas/job";
import {
  describeSettings,
  initialValues,
  parseAreas,
  settingsError,
  TOOL_OPTIONS,
  toolOptions,
  toParameters,
} from "../lib/tool-options";
import { contentSecurityPolicy } from "../proxy";

describe("Return path after the sign-in", () => {
  it("accepts only paths of this website", () => {
    expect(safeReturnPath("/tools/ocr-pdf")).toBe("/tools/ocr-pdf");
    for (const bad of ["https://evil.example", "//evil.example", "/\\evil.example", "/a\nb", "", null, "/sign-in"]) {
      expect(safeReturnPath(bad)).toBe("/workspace");
    }
    expect(signInPath("/tools/a")).toBe("/sign-in?next=%2Ftools%2Fa");
  });
});

describe("Content security policy", () => {
  it("allows scripts only with the nonce, and the API", () => {
    const policy = contentSecurityPolicy("abc", "https://api.example.com/api/v1");
    const scripts = policy.split("; ").find((part) => part.startsWith("script-src"));
    expect(scripts).toBe("script-src 'self' 'nonce-abc' 'strict-dynamic'");
    expect(policy).toContain("connect-src 'self' https://api.example.com;");
    expect(policy).toContain("frame-ancestors 'none'");
  });
});

describe("Settings of the tools", () => {
  it("has settings for every tool that is available online", () => {
    const online = catalog.tools.filter((t) => t.platformStatus.website === "available");
    expect(online.map((t) => t.id).filter((id) => !(id in TOOL_OPTIONS))).toEqual([]);
  });

  it("never shows a password in the review", () => {
    const options = toolOptions("protect-pdf");
    const values = { ...initialValues(options), password: "top secret", confirm: "top secret" };
    expect(settingsError(options, values)).toBeNull();
    expect(JSON.stringify(describeSettings(options, values))).not.toContain("top secret");
    expect(toParameters(options, values)).not.toHaveProperty("confirm");
    expect(settingsError(options, { ...values, confirm: "other" })).toMatch(/not the same/);
  });

  it("needs a target and a confirmation for a redaction", () => {
    const options = toolOptions("redact-pdf");
    const values = initialValues(options);
    expect(settingsError(options, { ...values, confirmed: true })).not.toBeNull();
    expect(settingsError(options, { ...values, terms: "A" })).not.toBeNull();
    const ready = { ...values, terms: " A \n\nB", areas: "1, 72, 100, 200, 20", confirmed: true };
    expect(settingsError(options, ready)).toBeNull();
    expect(toParameters(options, ready)).toEqual({
      terms: ["A", "B"],
      regions: [{ page: 1, x: 72, y: 100, width: 200, height: 20 }],
      sanitizeMetadata: true,
    });
  });

  it("refuses incomplete areas", () => {
    for (const bad of ["1, 2, 3", "0, 1, 1, 5, 5", "1, 1, 1, 0, 5", "a, 1, 1, 5, 5"]) {
      expect(parseAreas(bad)).toBeNull();
    }
    expect(parseAreas("")).toEqual([]);
  });
});

describe("Description of a result", () => {
  const result = (metadata: Record<string, unknown>) => ({ metadata }) as unknown as JobResult;

  it("says when compression did not help", () => {
    const rows = (metadata: Record<string, unknown>) => describeResult("compress-pdf", result(metadata));
    expect(rows({ reduced: false, percentChange: 0 })[0].value).toMatch(/original file/);
    expect(rows({ reduced: true, percentChange: -41.5 })[0].value).toBe("41.5%");
  });

  it("passes on the notes of the server", () => {
    expect(resultWarnings(result({ warnings: ["Pages became images."] }))).toEqual(["Pages became images."]);
    expect(resultWarnings(result({}))).toEqual([]);
  });
});
