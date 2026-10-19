import * as React from "react";
import Link from "next/link";
import { cn } from "@/lib/utilities/cn";
import { ToolSummary } from "@/lib/schemas/catalog";
import { ShieldCheck, Cloud, Laptop, Globe } from "lucide-react";

export interface ToolCardProps {
  tool: ToolSummary;
  className?: string;
}

export function ToolCard({ tool, className }: ToolCardProps) {
  const renderExecutionBadge = (mode: string) => {
    switch (mode) {
      case "local":
        return (
          <span
            key={mode}
            title="Runs locally on device"
            className="inline-flex items-center gap-1 px-1.5 py-0.5 text-[10px] font-medium rounded bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400 border border-emerald-200/50 dark:border-emerald-900/50"
          >
            <Laptop className="w-2.5 h-2.5" />
            Local
          </span>
        );
      case "browser":
        return (
          <span
            key={mode}
            title="Runs directly inside web browser"
            className="inline-flex items-center gap-1 px-1.5 py-0.5 text-[10px] font-medium rounded bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-400 border border-blue-200/50 dark:border-blue-900/50"
          >
            <Globe className="w-2.5 h-2.5" />
            Browser
          </span>
        );
      case "server":
        return (
          <span
            key={mode}
            title="Processed on secure server"
            className="inline-flex items-center gap-1 px-1.5 py-0.5 text-[10px] font-medium rounded bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300 border border-zinc-200 dark:border-zinc-700"
          >
            <Cloud className="w-2.5 h-2.5" />
            Server
          </span>
        );
      default:
        return null;
    }
  };

  return (
    <Link
      href={tool.route}
      className={cn(
        "group relative flex flex-col justify-between p-5 rounded-xl border border-zinc-200 bg-white transition-all",
        "hover:border-zinc-400 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-700",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
        className
      )}
    >
      <div>
        <div className="flex items-center justify-between mb-3">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
            {tool.category}
          </span>
          {tool.status !== "available" && (
            <span className="px-2 py-0.5 text-[10px] font-medium rounded-full bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-400 border border-amber-200/50">
              {tool.status === "in_development" ? "In Development" : "Planned"}
            </span>
          )}
        </div>

        <h3 className="text-base font-semibold text-zinc-900 group-hover:text-brand-600 dark:text-zinc-100 transition-colors">
          {tool.displayName || tool.name}
        </h3>

        <div className="flex flex-wrap gap-1.5 mt-3">
          {tool.executionModes.map(renderExecutionBadge)}
          {!tool.requiresNetwork && (
            <span
              title="Zero network transmission required"
              className="inline-flex items-center gap-1 px-1.5 py-0.5 text-[10px] font-medium rounded bg-zinc-50 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400 border border-zinc-200/60 dark:border-zinc-700"
            >
              <ShieldCheck className="w-2.5 h-2.5 text-emerald-600" />
              Offline
            </span>
          )}
        </div>
      </div>
    </Link>
  );
}
