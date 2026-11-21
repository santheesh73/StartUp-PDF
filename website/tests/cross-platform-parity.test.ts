/**
 * Cross-Platform Parity and Contract Reconciliation Tests for Website.
 *
 * Verifies:
 * - Canonical 33 tool ID alignment with contracts/tool-catalog.json
 * - Page range parsing syntax parity with Mobile and Backend ("odd", "even", "all", "1-3; 5")
 * - Page permutation validation parity for organize-pages
 * - Rotation normalization modulo 360
 * - Filename sanitization against traversal and illegal characters
 */

import { describe, it, expect } from "vitest";
import toolCatalogData from "../../contracts/tool-catalog.json";
import { getAllTools, getToolById, ONLINE_VERIFIED_TOOLS, MOBILE_OFFLINE_TOOLS } from "../lib/catalog";
import {
  parsePageRanges,
  parsePermutation,
  validateRotationParameters,
  sanitizeFilename,
} from "../lib/validation";

describe("Cross-Platform Parity & Invariant Tests", () => {
  describe("Canonical Tool IDs and Categories", () => {
    it("matches all 33 canonical tool IDs from contracts/tool-catalog.json", () => {
      const contractIds = toolCatalogData.tools.map((t) => t.id);
      expect(contractIds).toHaveLength(33);

      const loadedTools = getAllTools();
      expect(loadedTools).toHaveLength(33);

      for (const id of contractIds) {
        const found = getToolById(id);
        expect(found, `Tool ID ${id} must exist in web catalog`).toBeDefined();
        expect(found?.id).toBe(id);
      }
    });

    it("verifies dual-platform verified tool set", () => {
      // 8 tools verified on both mobile offline engine and online backend standard engine
      const dualVerified = Array.from(ONLINE_VERIFIED_TOOLS).filter((id) =>
        MOBILE_OFFLINE_TOOLS.has(id)
      );
      expect(dualVerified).toContain("rotate-pdf");
      expect(dualVerified).toContain("organize-pages");
      expect(dualVerified).toContain("remove-pages");
      expect(dualVerified).toContain("extract-pages");
      expect(dualVerified).toContain("edit-pdf");
      expect(dualVerified).toContain("pdf-forms");
      expect(dualVerified).toContain("sign-pdf");
      expect(dualVerified).toContain("compare-pdf");
      expect(dualVerified).toHaveLength(8);
    });
  });

  describe("Page Range & Permutation Syntax Parity", () => {
    it("parses 'all', 'odd', and 'even' keywords with document page bounds", () => {
      const allRes = parsePageRanges("all", 5);
      expect(allRes.valid).toBe(true);
      expect(allRes.pages).toBeUndefined(); // undefined signifies all pages

      const oddRes = parsePageRanges("odd", 5);
      expect(oddRes.valid).toBe(true);
      expect(oddRes.pages).toEqual([1, 3, 5]);

      const evenRes = parsePageRanges("even", 5);
      expect(evenRes.valid).toBe(true);
      expect(evenRes.pages).toEqual([2, 4]);
    });

    it("parses mixed comma and semicolon delimited ranges identically to mobile", () => {
      const mixedRes = parsePageRanges("1, 3-4; 5", 6);
      expect(mixedRes.valid).toBe(true);
      expect(mixedRes.pages).toEqual([1, 3, 4, 5]);
    });

    it("rejects out-of-bounds page selections with actionable message", () => {
      const outOfBounds = parsePageRanges("1-7", 5);
      expect(outOfBounds.valid).toBe(false);
      expect(outOfBounds.error).toContain("exceeds document total of 5 pages");
    });

    it("validates organize-pages permutations", () => {
      const validPerm = parsePermutation("3, 1, 2", 3);
      expect(validPerm.valid).toBe(true);
      expect(validPerm.order).toEqual([3, 1, 2]);

      const dupPerm = parsePermutation("1, 1, 2", 3);
      expect(dupPerm.valid).toBe(false);
      expect(dupPerm.error).toContain("Duplicate page number");

      const wrongLen = parsePermutation("2, 1", 3);
      expect(wrongLen.valid).toBe(false);
      expect(wrongLen.error).toContain("Expected exactly 3 pages");
    });
  });

  describe("Rotation Normalization", () => {
    it("normalizes angles modulo 360", () => {
      expect(validateRotationParameters({ angle: 90 }).angle).toBe(90);
      expect(validateRotationParameters({ angle: 180 }).angle).toBe(180);
      expect(validateRotationParameters({ angle: 270 }).angle).toBe(270);
      expect(validateRotationParameters({ angle: 360 }).angle).toBe(0);
      expect(validateRotationParameters({ angle: -90 }).angle).toBe(270);
    });
  });

  describe("Filename Sanitization Parity", () => {
    it("neutralizes directory traversal patterns", () => {
      expect(sanitizeFilename("../../../etc/passwd.pdf")).toBe("passwd.pdf");
      expect(sanitizeFilename("..\\..\\windows\\system32\\calc.pdf")).toBe("calc.pdf");
    });

    it("sanitizes illegal OS characters while preserving valid PDF names", () => {
      expect(sanitizeFilename("invoice*draft?.pdf")).toBe("invoice_draft_.pdf");
    });
  });
});
