import * as React from "react";
import Link from "next/link";
import { ArrowLeft, Cloud, Laptop, ShieldCheck, Clock } from "lucide-react";
import { EnrichedToolItem } from "@/lib/catalog";

export interface ToolHeaderProps {
  tool: EnrichedToolItem;
  showBackLink?: boolean;
}

export function ToolHeader({ tool, showBackLink = true }: ToolHeaderProps) {
  return (
    <div className="border-b border-zinc-200 dark:border-zinc-800 pb-6 mb-8">
      {showBackLink && (
        <Link
          href="/tools"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 mb-4 transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          Back to all tools
        </Link>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-brand-600 dark:text-brand-400">
              {tool.category}
            </span>
            <span className="text-zinc-300 dark:text-zinc-700">&bull;</span>
            <span className="text-xs text-zinc-500">{tool.id}</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-900 dark:text-zinc-50">
            {tool.displayName || tool.name}
          </h1>
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400 max-w-3xl leading-relaxed">
            {tool.description}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
          {tool.isOnlineSupported ? (
            <span
              title="Verified for online server processing"
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-900"
            >
              <Cloud className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
              Online Server Ready
            </span>
          ) : tool.isMobileSupported ? (
            <span
              title="Verified for offline on-device processing in mobile app"
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300 border border-blue-200 dark:border-blue-900"
            >
              <Laptop className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400" />
              Mobile Offline App
            </span>
          ) : (
            <span
              title="Tool specification cataloged; engine under evaluation"
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-700 dark:bg-amber-950/50 dark:text-amber-300 border border-amber-200 dark:border-amber-900"
            >
              <Clock className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400" />
              Planned Roadmap
            </span>
          )}

          {!tool.requiresNetwork && (
            <span
              title="Zero telemetry tracking"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300 border border-zinc-200 dark:border-zinc-700"
            >
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
              Confidential
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
