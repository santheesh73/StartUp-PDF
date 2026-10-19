import * as React from "react";
import { cn } from "@/lib/utilities/cn";
import { JobStatus } from "@/lib/schemas/job";
import { CheckCircle2, AlertCircle, Clock, Loader2, Ban, AlertTriangle } from "lucide-react";

export interface StatusIndicatorProps {
  status: JobStatus;
  showIcon?: boolean;
  className?: string;
}

export function StatusIndicator({
  status,
  showIcon = true,
  className,
}: StatusIndicatorProps) {
  const getStatusConfig = (s: JobStatus) => {
    switch (s) {
      case "queued":
      case "pending":
        return {
          label: "Queued",
          icon: <Clock className="w-3.5 h-3.5" />,
          classes:
            "bg-zinc-100 text-zinc-700 border-zinc-200 dark:bg-zinc-800 dark:text-zinc-300 dark:border-zinc-700",
        };
      case "processing":
        return {
          label: "Processing",
          icon: <Loader2 className="w-3.5 h-3.5 animate-spin text-brand-600" />,
          classes:
            "bg-red-50 text-brand-700 border-red-200 dark:bg-red-950/40 dark:text-brand-400 dark:border-red-900/50",
        };
      case "succeeded":
      case "completed":
        return {
          label: "Completed",
          icon: <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />,
          classes:
            "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900/50",
        };
      case "failed":
        return {
          label: "Failed",
          icon: <AlertCircle className="w-3.5 h-3.5 text-red-600 dark:text-red-400" />,
          classes:
            "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-900/50",
        };
      case "cancelled":
        return {
          label: "Cancelled",
          icon: <Ban className="w-3.5 h-3.5 text-zinc-500" />,
          classes:
            "bg-zinc-100 text-zinc-600 border-zinc-200 dark:bg-zinc-800 dark:text-zinc-400 dark:border-zinc-700",
        };
      case "expired":
        return {
          label: "Expired",
          icon: <AlertTriangle className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400" />,
          classes:
            "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-900/50",
        };
    }
  };

  const config = getStatusConfig(status);

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-full border",
        config.classes,
        className
      )}
    >
      {showIcon && config.icon}
      <span>{config.label}</span>
    </span>
  );
}
