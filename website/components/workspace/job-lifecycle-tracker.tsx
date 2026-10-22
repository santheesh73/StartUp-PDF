import * as React from "react";
import { Loader2, AlertCircle, Ban, Clock, RefreshCw, XCircle } from "lucide-react";
import { JobResponse } from "@/lib/schemas/job";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utilities/cn";

export interface JobLifecycleTrackerProps {
  job: JobResponse | null;
  isPolling: boolean;
  onCancel: () => void;
  onRetry: () => void;
  isCancelling?: boolean;
}

export function JobLifecycleTracker({
  job,
  isPolling,
  onCancel,
  onRetry,
  isCancelling = false,
}: JobLifecycleTrackerProps) {
  if (!job) return null;

  const isTerminal =
    job.status === "succeeded" ||
    job.status === "failed" ||
    job.status === "cancelled" ||
    job.status === "expired" ||
    job.status === "completed";

  const renderStatusBadge = () => {
    switch (job.status) {
      case "queued":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border border-amber-200 dark:border-amber-900">
            <Clock className="w-3.5 h-3.5 text-amber-500 animate-pulse" />
            Queued
          </span>
        );
      case "processing":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300 border border-blue-200 dark:border-blue-900">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-blue-500" />
            Processing ({job.progressPercent}%)
          </span>
        );
      case "failed":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300 border border-red-200 dark:border-red-900">
            <XCircle className="w-3.5 h-3.5 text-red-500" />
            Failed
          </span>
        );
      case "cancelled":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300 border border-zinc-200 dark:border-zinc-700">
            <Ban className="w-3.5 h-3.5 text-zinc-500" />
            Cancelled
          </span>
        );
      case "expired":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border border-amber-200 dark:border-amber-900">
            <Clock className="w-3.5 h-3.5 text-amber-500" />
            Result Expired
          </span>
        );
      default:
        return null;
    }
  };

  const getStatusText = () => {
    switch (job.status) {
      case "queued":
        return "Your job has been queued in the processing pool and is waiting for a background worker...";
      case "processing":
        return "ISO 32000-1 engine is applying page transformations and validating structural integrity...";
      case "failed":
        return job.error?.message || "Processing encountered an unexpected error.";
      case "cancelled":
        return "This processing job was cancelled before or during execution.";
      case "expired":
        return "The output document for this job has expired under our 60-minute automated retention policy.";
      default:
        return "";
    }
  };

  return (
    <div
      role="status"
      aria-live="polite"
      className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 shadow-sm space-y-4"
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-zinc-500">Job ID:</span>
          <code className="text-xs px-1.5 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 font-mono">
            {job.jobId}
          </code>
        </div>
        {renderStatusBadge()}
      </div>

      {/* Progress Bar */}
      {(job.status === "queued" || job.status === "processing") && (
        <div className="space-y-2">
          <div className="w-full bg-zinc-100 dark:bg-zinc-800 rounded-full h-2.5 overflow-hidden">
            <div
              className={cn(
                "h-2.5 rounded-full transition-all duration-300",
                job.status === "queued"
                  ? "bg-amber-500 w-2 animate-pulse"
                  : "bg-brand-600"
              )}
              style={
                job.status === "processing"
                  ? { width: `${Math.max(job.progressPercent, 5)}%` }
                  : undefined
              }
            />
          </div>
          <div className="flex justify-between text-[11px] text-zinc-400">
            <span>{isPolling ? "Live polling updates active" : "Waiting for response..."}</span>
            <span>{job.progressPercent}%</span>
          </div>
        </div>
      )}

      <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
        {getStatusText()}
      </p>

      {/* Failure Details */}
      {job.status === "failed" && job.error && (
        <div
          role="alert"
          className="p-3.5 rounded-lg text-xs bg-red-50 text-red-700 dark:bg-red-950/30 dark:text-red-400 border border-red-200 dark:border-red-900 space-y-1"
        >
          <div className="font-semibold flex items-center gap-1.5">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span>Code: {job.error.code}</span>
          </div>
          <p>{job.error.message}</p>
          {job.error.correlationId && (
            <p className="text-[10px] text-zinc-500 mt-1">
              Correlation ID: {job.error.correlationId}
            </p>
          )}
        </div>
      )}

      {/* Action Buttons */}
      <div className="flex items-center gap-3 pt-2">
        {!isTerminal && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={isCancelling}
            onClick={onCancel}
            className="text-xs text-zinc-600 dark:text-zinc-300"
          >
            {isCancelling ? (
              <>
                <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" />
                Cancelling...
              </>
            ) : (
              <>
                <Ban className="w-3.5 h-3.5 mr-1.5" />
                Cancel Operation
              </>
            )}
          </Button>
        )}

        {isTerminal && (job.status === "failed" || job.status === "cancelled" || job.status === "expired") && (
          <Button
            type="button"
            size="sm"
            onClick={onRetry}
            className="text-xs flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Try Again
          </Button>
        )}
      </div>
    </div>
  );
}
