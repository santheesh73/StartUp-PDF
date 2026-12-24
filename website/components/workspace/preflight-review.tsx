import * as React from "react";
import { ShieldCheck, Play, Loader2, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";

export interface PreflightReviewProps {
  toolName: string;
  selectedFile: File | null;
  settingsDescription: string;
  isReady: boolean;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onSubmit: () => void;
}

export function PreflightReview({
  toolName,
  selectedFile,
  settingsDescription,
  isReady,
  isSubmitting,
  errorMessage,
  onSubmit,
}: PreflightReviewProps) {
  return (
    <div className="space-y-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50/60 dark:bg-zinc-900/40 p-5">
      <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
        4. Preflight Review & Execution
      </h3>

      <div className="space-y-2 text-xs text-zinc-600 dark:text-zinc-400">
        <div className="flex justify-between py-1 border-b border-zinc-200/60 dark:border-zinc-800">
          <span className="font-medium text-zinc-500">Operation:</span>
          <span className="font-semibold text-zinc-800 dark:text-zinc-200">{toolName}</span>
        </div>
        <div className="flex justify-between py-1 border-b border-zinc-200/60 dark:border-zinc-800">
          <span className="font-medium text-zinc-500">Input Document:</span>
          <span className="font-semibold text-zinc-800 dark:text-zinc-200 truncate max-w-[200px]">
            {selectedFile ? selectedFile.name : "None selected"}
          </span>
        </div>
        <div className="flex justify-between py-1 border-b border-zinc-200/60 dark:border-zinc-800">
          <span className="font-medium text-zinc-500">Parameters:</span>
          <span className="font-semibold text-zinc-800 dark:text-zinc-200">{settingsDescription}</span>
        </div>
        <div className="flex items-start gap-2 pt-2 text-[11px] text-zinc-500 leading-relaxed">
          <ShieldCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400 flex-shrink-0 mt-0.5" />
          <span>
            Processing takes place in isolated sandbox memory. Temporary files are automatically
            deleted about 60 minutes after they were stored.
          </span>
        </div>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="flex items-start gap-2.5 p-3 rounded-lg text-xs bg-red-50 text-red-700 dark:bg-red-950/30 dark:text-red-400 border border-red-200 dark:border-red-900"
        >
          <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <span>{errorMessage}</span>
        </div>
      )}

      <Button
        type="button"
        disabled={!isReady || isSubmitting}
        onClick={onSubmit}
        className="w-full h-11 text-sm font-semibold flex items-center justify-center gap-2"
      >
        {isSubmitting ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Submitting to Processing Engine...</span>
          </>
        ) : (
          <>
            <Play className="w-4 h-4 fill-current" />
            <span>Start {toolName}</span>
          </>
        )}
      </Button>
    </div>
  );
}
