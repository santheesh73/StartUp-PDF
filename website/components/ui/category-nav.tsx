import * as React from "react";
import { cn } from "@/lib/utilities/cn";
import { ToolCategory } from "@/lib/schemas/catalog";

export interface CategoryNavProps {
  selectedCategory: ToolCategory | "all";
  onSelectCategory: (category: ToolCategory | "all") => void;
  className?: string;
}

export const CATEGORIES: { id: ToolCategory | "all"; label: string }[] = [
  { id: "all", label: "All Tools" },
  { id: "organize", label: "Organize" },
  { id: "optimize", label: "Optimize" },
  { id: "convert-to-pdf", label: "Convert to PDF" },
  { id: "convert-from-pdf", label: "Convert from PDF" },
  { id: "edit", label: "Edit" },
  { id: "security", label: "Security" },
  { id: "scan", label: "Scan & OCR" },
  { id: "ai", label: "AI & Language" },
];

export function CategoryNav({
  selectedCategory,
  onSelectCategory,
  className,
}: CategoryNavProps) {
  return (
    <nav
      role="tablist"
      aria-label="Tool Categories"
      className={cn("flex flex-wrap gap-2 overflow-x-auto py-2", className)}
    >
      {CATEGORIES.map((cat) => {
        const isSelected = selectedCategory === cat.id;
        return (
          <button
            key={cat.id}
            role="tab"
            aria-selected={isSelected}
            onClick={() => onSelectCategory(cat.id)}
            className={cn(
              "px-3.5 py-1.5 text-xs font-medium rounded-full transition-colors whitespace-nowrap",
              "border focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
              isSelected
                ? "bg-zinc-900 text-white border-zinc-900 dark:bg-zinc-100 dark:text-zinc-900 dark:border-zinc-100"
                : "bg-white text-zinc-600 border-zinc-200 hover:border-zinc-300 hover:bg-zinc-50 dark:bg-zinc-900 dark:text-zinc-300 dark:border-zinc-800 dark:hover:bg-zinc-800"
            )}
          >
            {cat.label}
          </button>
        );
      })}
    </nav>
  );
}
