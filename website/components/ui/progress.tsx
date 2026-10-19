import * as React from "react";
import { cn } from "@/lib/utilities/cn";

export interface ProgressProps {
  value?: number; // 0-100; undefined indicates indeterminate
  stageMessage?: string;
  showPercent?: boolean;
  className?: string;
}

export function Progress({
  value,
  stageMessage,
  showPercent = true,
  className,
}: ProgressProps) {
  const isDeterminate = typeof value === "number";
  const clampedValue = isDeterminate ? Math.min(100, Math.max(0, value)) : undefined;

  return (
    <div className={cn("w-full space-y-1.5", className)}>
      {(stageMessage || (isDeterminate && showPercent)) && (
        <div className="flex justify-between items-center text-xs text-zinc-600 dark:text-zinc-400">
          <span className="truncate">{stageMessage}</span>
          {isDeterminate && showPercent && (
            <span className="font-mono font-medium text-zinc-800 dark:text-zinc-200">
              {Math.round(clampedValue!)}%
            </span>
          )}
        </div>
      )}

      <div
        role="progressbar"
        aria-valuenow={isDeterminate ? clampedValue : undefined}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={stageMessage || "Processing progress"}
        className="h-2 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800"
      >
        {isDeterminate ? (
          <div
            className="h-full bg-brand-600 rounded-full transition-all duration-300 ease-out"
            style={{ width: `${clampedValue}%` }}
          />
        ) : (
          <div className="h-full bg-brand-600 rounded-full animate-indeterminate" />
        )}
      </div>
    </div>
  );
}
