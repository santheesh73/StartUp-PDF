"use client";

import * as React from "react";
import Link from "next/link";
import { Search, Filter, Cloud, Laptop, Clock, ArrowRight } from "lucide-react";
import {
  getAllTools,
  getCategories,
  searchTools,
  EnrichedToolItem,
  CapabilityStatus,
} from "@/lib/catalog";
import { cn } from "@/lib/utilities/cn";

export default function ToolsCatalogPage() {
  const allTools = React.useMemo(() => getAllTools(), []);
  const categories = React.useMemo(() => getCategories(), []);

  const [searchQuery, setSearchQuery] = React.useState<string>("");
  const [selectedCategory, setSelectedCategory] = React.useState<string>("all");
  const [selectedCapability, setSelectedCapability] = React.useState<
    "all" | "online" | "mobile" | "planned"
  >("all");

  const filteredTools = React.useMemo(() => {
    return searchTools(searchQuery, selectedCategory, selectedCapability);
  }, [searchQuery, selectedCategory, selectedCapability]);

  const onlineCount = React.useMemo(
    () => allTools.filter((t) => t.isOnlineSupported).length,
    [allTools]
  );
  const mobileCount = React.useMemo(
    () => allTools.filter((t) => t.isMobileSupported).length,
    [allTools]
  );
  const plannedCount = React.useMemo(
    () => allTools.filter((t) => !t.isOnlineSupported && !t.isMobileSupported).length,
    [allTools]
  );

  const renderBadge = (status: CapabilityStatus) => {
    switch (status) {
      case "online_verified":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-semibold rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-900">
            <Cloud className="w-2.5 h-2.5 text-emerald-500" />
            Online Ready
          </span>
        );
      case "mobile_offline":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-semibold rounded-full bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300 border border-blue-200 dark:border-blue-900">
            <Laptop className="w-2.5 h-2.5 text-blue-500" />
            Mobile Offline
          </span>
        );
      case "in_development":
      case "planned":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-semibold rounded-full bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400 border border-zinc-200 dark:border-zinc-700">
            <Clock className="w-2.5 h-2.5 text-zinc-400" />
            {status === "planned" ? "Planned" : "In Development"}
          </span>
        );
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
      {/* Page Header */}
      <div className="text-center max-w-3xl mx-auto mb-12">
        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-brand-50 text-brand-700 dark:bg-brand-950/50 dark:text-brand-300 border border-brand-200 dark:border-brand-900 mb-4">
          Canonical Catalog &bull; 33 PDF Tools
        </div>
        <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-zinc-900 dark:text-zinc-50">
          PDF Utility Catalog
        </h1>
        <p className="mt-4 text-base text-zinc-600 dark:text-zinc-400 leading-relaxed">
          Explore all 33 cataloged operations. Startup-PDF honestly reports which tools are verified
          online, which run 100% offline in our mobile app, and which are scheduled on the roadmap.
        </p>
      </div>

      {/* Filter and Search Bar */}
      <div className="space-y-4 mb-8">
        <div className="flex flex-col sm:flex-row items-center gap-4">
          {/* Search Input */}
          <div className="relative w-full sm:flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search tools by name, operation, or keyword..."
              aria-label="Search tools catalog"
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-sm text-zinc-900 dark:text-zinc-100 placeholder:text-zinc-400 focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>

          {/* Capability Filter Tabs */}
          <div className="flex items-center gap-1.5 p-1 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-xs font-medium self-stretch sm:self-auto overflow-x-auto">
            <button
              type="button"
              onClick={() => setSelectedCapability("all")}
              className={cn(
                "px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap",
                selectedCapability === "all"
                  ? "bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 shadow-xs"
                  : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900"
              )}
            >
              All ({allTools.length})
            </button>
            <button
              type="button"
              onClick={() => setSelectedCapability("online")}
              className={cn(
                "px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap flex items-center gap-1",
                selectedCapability === "online"
                  ? "bg-white dark:bg-zinc-800 text-emerald-600 dark:text-emerald-400 shadow-xs"
                  : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900"
              )}
            >
              <Cloud className="w-3 h-3 text-emerald-500" />
              Online Ready ({onlineCount})
            </button>
            <button
              type="button"
              onClick={() => setSelectedCapability("mobile")}
              className={cn(
                "px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap flex items-center gap-1",
                selectedCapability === "mobile"
                  ? "bg-white dark:bg-zinc-800 text-blue-600 dark:text-blue-400 shadow-xs"
                  : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900"
              )}
            >
              <Laptop className="w-3 h-3 text-blue-500" />
              Mobile App ({mobileCount})
            </button>
            <button
              type="button"
              onClick={() => setSelectedCapability("planned")}
              className={cn(
                "px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap",
                selectedCapability === "planned"
                  ? "bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 shadow-xs"
                  : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900"
              )}
            >
              Planned ({plannedCount})
            </button>
          </div>
        </div>

        {/* Category Filter Pills */}
        <div className="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-none">
          <button
            type="button"
            onClick={() => setSelectedCategory("all")}
            className={cn(
              "px-3 py-1 rounded-full text-xs font-medium transition-colors whitespace-nowrap border",
              selectedCategory === "all"
                ? "bg-brand-600 border-brand-600 text-white"
                : "border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-zinc-600 dark:text-zinc-400 hover:border-zinc-300"
            )}
          >
            All Categories
          </button>
          {categories.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => setSelectedCategory(cat.id)}
              className={cn(
                "px-3 py-1 rounded-full text-xs font-medium transition-colors whitespace-nowrap border",
                selectedCategory === cat.id
                  ? "bg-brand-600 border-brand-600 text-white"
                  : "border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-zinc-600 dark:text-zinc-400 hover:border-zinc-300"
              )}
            >
              {cat.label} ({cat.count})
            </button>
          ))}
        </div>
      </div>

      {/* Tools Grid */}
      {filteredTools.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredTools.map((tool: EnrichedToolItem) => (
            <Link
              key={tool.id}
              href={`/tools/${tool.id}`}
              className={cn(
                "group relative flex flex-col justify-between p-5 rounded-xl border transition-all",
                "bg-white dark:bg-zinc-900 border-zinc-200 dark:border-zinc-800 hover:border-zinc-400 dark:hover:border-zinc-700 hover:shadow-sm",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                tool.isOnlineSupported && "ring-1 ring-emerald-500/30 border-emerald-300 dark:border-emerald-800"
              )}
            >
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
                    {tool.category}
                  </span>
                  {renderBadge(tool.capabilityStatus)}
                </div>

                <h2 className="text-base font-bold text-zinc-900 group-hover:text-brand-600 dark:text-zinc-100 transition-colors">
                  {tool.displayName || tool.name}
                </h2>

                <p className="mt-2 text-xs text-zinc-600 dark:text-zinc-400 line-clamp-2 leading-relaxed">
                  {tool.description}
                </p>
              </div>

              <div className="mt-5 pt-3 border-t border-zinc-100 dark:border-zinc-800 flex items-center justify-between text-xs text-zinc-500">
                <span className="truncate max-w-[180px]">
                  {tool.inputTypes[0]} &rarr; {tool.outputTypes[0]}
                </span>
                <span className="inline-flex items-center gap-1 font-medium text-brand-600 dark:text-brand-400 group-hover:translate-x-0.5 transition-transform">
                  Open
                  <ArrowRight className="w-3.5 h-3.5" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      ) : (
        /* Empty State */
        <div className="text-center py-16 rounded-xl border border-dashed border-zinc-200 dark:border-zinc-800">
          <Filter className="w-8 h-8 mx-auto text-zinc-400 mb-3" />
          <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
            No matching tools found
          </h3>
          <p className="text-xs text-zinc-500 mt-1 max-w-sm mx-auto">
            Try adjusting your search query or reset filters to explore all 33 cataloged tools.
          </p>
          <button
            type="button"
            onClick={() => {
              setSearchQuery("");
              setSelectedCategory("all");
              setSelectedCapability("all");
            }}
            className="mt-4 px-3.5 py-1.5 text-xs font-semibold text-brand-600 hover:text-brand-700 bg-brand-50 rounded-lg dark:bg-brand-950/40"
          >
            Reset Filters
          </button>
        </div>
      )}
    </div>
  );
}
