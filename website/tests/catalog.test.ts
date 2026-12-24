import { describe, it, expect } from "vitest";
import {
  getAllTools,
  getToolById,
  getToolsByCategory,
  getCategories,
  searchTools,
  ONLINE_VERIFIED_TOOLS,
  MOBILE_OFFLINE_TOOLS,
} from "../lib/catalog";

describe("Catalog & Capability Resolution Tests", () => {
  it("loads exactly 33 canonical tools from the specification", () => {
    const tools = getAllTools();
    expect(tools).toHaveLength(33);
  });

  it("accurately classifies rotate-pdf as online_verified", () => {
    const rotateTool = getToolById("rotate-pdf");
    expect(rotateTool).toBeDefined();
    expect(rotateTool?.capabilityStatus).toBe("online_verified");
    expect(rotateTool?.isOnlineSupported).toBe(true);
    expect(rotateTool?.capabilityBadgeText).toBe("Online Ready");
    expect(ONLINE_VERIFIED_TOOLS.has("rotate-pdf")).toBe(true);
  });

  it("accurately classifies mobile offline tools and planned tools", () => {
    const tools = getAllTools();

    // Verify 17 mobile offline tools
    expect(MOBILE_OFFLINE_TOOLS.size).toBe(17);
    const mobileTools = tools.filter((t) => t.isMobileSupported);
    expect(mobileTools).toHaveLength(17);

    // Verify 5 planned tools (rest verified in mobile or online engine)
    const plannedTools = tools.filter((t) => t.capabilityStatus === "planned");
    expect(plannedTools).toHaveLength(5);

    for (const tool of plannedTools) {
      expect(tool.isOnlineSupported).toBe(false);
      expect(tool.isMobileSupported).toBe(false);
      expect(tool.capabilityBadgeText).toBe("Planned");
    }
  });

  it("retrieves tool by ID or returns undefined for unknown ID", () => {
    const merge = getToolById("merge-pdf");
    expect(merge?.id).toBe("merge-pdf");
    expect(merge?.category).toBe("organize");

    const nonExistent = getToolById("unknown-tool-id");
    expect(nonExistent).toBeUndefined();
  });

  it("filters tools correctly by category", () => {
    const organizeTools = getToolsByCategory("organize");
    expect(organizeTools.length).toBeGreaterThan(0);
    expect(organizeTools.every((t) => t.category === "organize")).toBe(true);

    const editTools = getToolsByCategory("edit");
    expect(editTools.some((t) => t.id === "rotate-pdf")).toBe(true);
  });

  it("provides all 8 standard categories with counts summing to 33", () => {
    const categories = getCategories();
    expect(categories).toHaveLength(8);

    const totalCount = categories.reduce((sum, cat) => sum + cat.count, 0);
    expect(totalCount).toBe(33);
  });

  describe("searchTools", () => {
    it("searches by tool name and keyword", () => {
      const results = searchTools("rotate");
      expect(results.some((t) => t.id === "rotate-pdf")).toBe(true);

      const splitResults = searchTools("divide");
      expect(splitResults.some((t) => t.id === "split-pdf")).toBe(true);
    });

    it("filters search results by category", () => {
      const editResults = searchTools("", "edit");
      expect(editResults.every((t) => t.category === "edit")).toBe(true);
      expect(editResults.some((t) => t.id === "rotate-pdf")).toBe(true);
    });

    it("filters search results by capability mode", () => {
      const onlineResults = searchTools("", "all", "online");
      expect(onlineResults).toHaveLength(19);
      expect(onlineResults.some((t) => t.id === "rotate-pdf")).toBe(true);
      expect(onlineResults.some((t) => t.id === "organize-pages")).toBe(true);
      expect(onlineResults.some((t) => t.id === "remove-pages")).toBe(true);
      expect(onlineResults.some((t) => t.id === "extract-pages")).toBe(true);
      expect(onlineResults.some((t) => t.id === "repair-pdf")).toBe(true);
      expect(onlineResults.some((t) => t.id === "protect-pdf")).toBe(true);
      expect(onlineResults.some((t) => t.id === "unlock-pdf")).toBe(true);
      expect(onlineResults.some((t) => t.id === "redact-pdf")).toBe(true);
      expect(onlineResults.some((t) => t.id === "ocr-pdf")).toBe(true);
      expect(onlineResults.some((t) => t.id === "edit-pdf")).toBe(true);
      expect(onlineResults.some((t) => t.id === "pdf-forms")).toBe(true);
      expect(onlineResults.some((t) => t.id === "sign-pdf")).toBe(true);
      expect(onlineResults.some((t) => t.id === "compare-pdf")).toBe(true);
      for (const id of [
        "word-to-pdf",
        "powerpoint-to-pdf",
        "excel-to-pdf",
        "pdf-to-word",
        "pdf-to-powerpoint",
        "pdf-to-excel",
      ]) {
        expect(onlineResults.some((t) => t.id === id)).toBe(true);
      }

      const mobileResults = searchTools("", "all", "mobile");
      expect(mobileResults).toHaveLength(17);

      const plannedResults = searchTools("", "all", "planned");
      expect(plannedResults).toHaveLength(5);
    });

    it("returns empty array when search query matches nothing", () => {
      const results = searchTools("nonexistenttoolquery12345");
      expect(results).toHaveLength(0);
    });
  });
});
