/**
 * Startup-PDF Canonical Catalog and Capability Resolution Service.
 *
 * Imports the canonical 33 tools from contracts/tool-catalog.json. The status of each
 * tool comes from its platformStatus there. This file holds no list of its own.
 */

import toolCatalogData from "../../contracts/tool-catalog.json";
import { ToolCategory, ToolItem } from "./schemas/catalog";

export type CapabilityStatus =
  | "online_verified"
  | "mobile_offline"
  | "in_development"
  | "planned";

export interface EnrichedToolItem extends ToolItem {
  capabilityStatus: CapabilityStatus;
  capabilityBadgeText: string;
  /** Proven on this website. */
  isOnlineSupported: boolean;
  /** Proven in the mobile app. */
  isMobileSupported: boolean;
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
  const isOnline = tool.platformStatus.website === "available";
  const isMobile = tool.platformStatus.mobile === "available";

  let capabilityStatus: CapabilityStatus = "planned";
  let capabilityBadgeText = "Planned";

  if (isOnline) {
    capabilityStatus = "online_verified";
    capabilityBadgeText = "Online Ready";
  } else if (isMobile) {
    capabilityStatus = "mobile_offline";
    capabilityBadgeText = "Mobile Offline";
  } else if (tool.platformStatus.website !== "planned") {
    capabilityStatus = "in_development";
    capabilityBadgeText = "In Development";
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
      if (capabilityFilter === "planned" && (tool.isOnlineSupported || tool.isMobileSupported)) {
        return false;
      }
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
