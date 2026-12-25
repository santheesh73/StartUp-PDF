import { describe, it, expect } from "vitest";
import {
  getAllTools,
  getToolById,
  getToolsByCategory,
  getCategories,
  searchTools,
} from "../lib/catalog";
import toolCatalogData from "../../contracts/tool-catalog.json";

describe("Catalog & Capability Resolution Tests", () => {
  it("loads exactly 33 canonical tools from the specification", () => {
    const tools = getAllTools();
    expect(tools).toHaveLength(33);
  });

  it("shows the status that the shared catalog gives for the website and the app", () => {
    for (const item of toolCatalogData.tools) {
      const tool = getToolById(item.id);
      const { website, mobile } = item.platformStatus;
      expect(tool?.isOnlineSupported, item.id).toBe(website === "available");
      expect(tool?.isMobileSupported, item.id).toBe(mobile === "available");
      if (website !== "available" && mobile !== "available") {
        expect(["In Development", "Planned"]).toContain(tool?.capabilityBadgeText);
      }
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
      const count = (test: (t: (typeof toolCatalogData.tools)[number]) => boolean) =>
        toolCatalogData.tools.filter(test).length;
      const online = count((t) => t.platformStatus.website === "available");
      const mobile = count((t) => t.platformStatus.mobile === "available");
      const neither = count(
        (t) => t.platformStatus.website !== "available" && t.platformStatus.mobile !== "available"
      );
      expect(online).toBeGreaterThan(0);
      expect(searchTools("", "all", "online")).toHaveLength(online);
      expect(searchTools("", "all", "mobile")).toHaveLength(mobile);
      expect(searchTools("", "all", "planned")).toHaveLength(neither);
    });

    it("returns empty array when search query matches nothing", () => {
      const results = searchTools("nonexistenttoolquery12345");
      expect(results).toHaveLength(0);
    });
  });
});
