/**
 * Startup-PDF Canonical Catalog and Capability Resolution Service.
 *
 * Imports the canonical 33 tools from contracts/tool-catalog.json and enriches
 * each tool with honest, verified capability status across online and mobile engines.
 */

import toolCatalogData from "../../contracts/tool-catalog.json";
import { ToolCategory, ToolItem } from "./schemas/catalog";

export type CapabilityStatus = "online_verified" | "mobile_offline" | "planned";

export interface EnrichedToolItem extends ToolItem {
  capabilityStatus: CapabilityStatus;
  capabilityBadgeText: string;
  isOnlineSupported: boolean;
  isMobileSupported: boolean;
}

/**
 * Tools genuinely supported by the backend (StandardPdfEngine and the Office converters).
 */
export const ONLINE_VERIFIED_TOOLS = new Set<string>([
  "rotate-pdf",
  "organize-pages",
  "remove-pages",
  "extract-pages",
  "repair-pdf",
  "unlock-pdf",
  "protect-pdf",
  "redact-pdf",
  "ocr-pdf",
  "edit-pdf",
  "pdf-forms",
  "sign-pdf",
  "compare-pdf",
  "word-to-pdf",
  "powerpoint-to-pdf",
  "excel-to-pdf",
  "pdf-to-word",
  "pdf-to-powerpoint",
  "pdf-to-excel",
]);

/**
 * Tools genuinely implemented and verified for 100% offline mobile execution in Phases 4 & 5.
 */
export const MOBILE_OFFLINE_TOOLS = new Set<string>([
  "merge-pdf",
  "split-pdf",
  "remove-pages",
  "extract-pages",
  "organize-pages",
  "compress-pdf",
  "jpg-to-pdf",
  "pdf-to-jpg",
  "rotate-pdf",
  "page-numbers",
  "watermark",
  "crop-pdf",
  "scan-to-pdf",
  "edit-pdf",
  "pdf-forms",
  "sign-pdf",
  "compare-pdf",
]);

/**
 * Advanced Document Conversion tools implemented in Phase 9.
 */
export const CONVERSION_TOOLS = new Set<string>([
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
]);

export function isConversionTool(toolId: string): boolean {
  return CONVERSION_TOOLS.has(toolId);
}

export const CATEGORY_LABELS: Record<ToolCategory, string> = {
  organize: "Organize PDF",
  optimize: "Optimize PDF",
  "convert-to-pdf": "Convert to PDF",
  "convert-from-pdf": "Convert from PDF",
  edit: "Edit PDF",
  security: "PDF Security",
  scan: "Scan & OCR",
  ai: "PDF Intelligence",
};

function enrichTool(raw: unknown): EnrichedToolItem {
  const tool = raw as ToolItem;
  const isOnline = ONLINE_VERIFIED_TOOLS.has(tool.id);
  const isMobile = MOBILE_OFFLINE_TOOLS.has(tool.id);

  let capabilityStatus: CapabilityStatus = "planned";
  let capabilityBadgeText = "Planned";

  if (isOnline) {
    capabilityStatus = "online_verified";
    capabilityBadgeText = "Online Ready";
  } else if (isMobile) {
    capabilityStatus = "mobile_offline";
    capabilityBadgeText = "Mobile Offline";
  }

  return {
    ...tool,
    capabilityStatus,
    capabilityBadgeText,
    isOnlineSupported: isOnline,
    isMobileSupported: isMobile,
  };
}

const enrichedTools: EnrichedToolItem[] = toolCatalogData.tools.map(enrichTool);
const toolsById: Map<string, EnrichedToolItem> = new Map(
  enrichedTools.map((t) => [t.id, t])
);

export function getAllTools(): EnrichedToolItem[] {
  return enrichedTools;
}

export function getToolById(id: string): EnrichedToolItem | undefined {
  return toolsById.get(id);
}

export function getToolsByCategory(category: ToolCategory): EnrichedToolItem[] {
  return enrichedTools.filter((t) => t.category === category);
}

export function getCategories(): {
  id: ToolCategory;
  label: string;
  count: number;
}[] {
  const categories: ToolCategory[] = [
    "organize",
    "optimize",
    "convert-to-pdf",
    "convert-from-pdf",
    "edit",
    "security",
    "scan",
    "ai",
  ];

  return categories.map((cat) => ({
    id: cat,
    label: CATEGORY_LABELS[cat] || cat,
    count: enrichedTools.filter((t) => t.category === cat).length,
  }));
}

export function searchTools(
  query: string,
  categoryFilter?: string,
  capabilityFilter?: "all" | "online" | "mobile" | "planned"
): EnrichedToolItem[] {
  const q = query.trim().toLowerCase();

  return enrichedTools.filter((tool) => {
    // Category match
    if (categoryFilter && categoryFilter !== "all" && tool.category !== categoryFilter) {
      return false;
    }

    // Capability match
    if (capabilityFilter && capabilityFilter !== "all") {
      if (capabilityFilter === "online" && !tool.isOnlineSupported) return false;
      if (capabilityFilter === "mobile" && !tool.isMobileSupported) return false;
      if (capabilityFilter === "planned" && tool.capabilityStatus !== "planned") return false;
    }

    // Search query match across id, name, displayName, description, capabilities
    if (q) {
      const matchName = tool.name.toLowerCase().includes(q);
      const matchDisplayName = tool.displayName?.toLowerCase().includes(q);
      const matchId = tool.id.toLowerCase().includes(q);
      const matchDesc = tool.description?.toLowerCase().includes(q);
      const matchCapabilities = tool.capabilities?.some((c) => c.toLowerCase().includes(q));

      if (!matchName && !matchDisplayName && !matchId && !matchDesc && !matchCapabilities) {
        return false;
      }
    }

    return true;
  });
}
