import * as React from "react";
import { cn } from "@/lib/utilities/cn";
import { AlertCircle, RotateCcw, X } from "lucide-react";
import { Button } from "./button";

export interface ErrorMessageProps {
  code?: string;
  message: string;
  correlationId?: string;
  retryable?: boolean;
  onRetry?: () => void;
  onDismiss?: () => void;
  className?: string;
}

export function ErrorMessage({
  code,
  message,
  correlationId,
  retryable = false,
  onRetry,
  onDismiss,
  className,
}: ErrorMessageProps) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col gap-2 p-4 rounded-xl border border-red-200 bg-red-50 text-red-900 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-200",
        className
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-600 dark:text-red-400 flex-shrink-0 mt-0.5" />
          <div className="space-y-1">
            {code && (
              <span className="font-mono text-xs font-semibold uppercase tracking-wider text-red-700 dark:text-red-400">
                {code}
              </span>
            )}
            <p className="text-sm font-medium leading-relaxed">{message}</p>
            {correlationId && (
              <p className="font-mono text-[11px] text-red-600/80 dark:text-red-400/80">
                Request ID: {correlationId}
              </p>
            )}
          </div>
        </div>

        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            aria-label="Dismiss error notice"
            className="p-1 rounded text-red-700 hover:bg-red-100 dark:text-red-400 dark:hover:bg-red-900/50"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {retryable && onRetry && (
        <div className="pt-2 pl-8">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRetry}
            className="border-red-300 text-red-800 hover:bg-red-100 dark:border-red-800 dark:text-red-300 dark:hover:bg-red-900/40"
          >
            <RotateCcw className="w-3.5 h-3.5 mr-1.5" />
            Try Again
          </Button>
        </div>
      )}
    </div>
  );
}
