"use client";

import * as React from "react";
import { Ban, Check, Loader2, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { errorHelp } from "@/lib/error-help";
import { JobStatus } from "@/lib/schemas/job";
import { cn } from "@/lib/utilities/cn";
import { Alert } from "./alert";

/** What is happening now. There is a percentage only where one can be measured. */
export type Progress =
  | { step: "uploading"; file: number; files: number; fraction: number }
  | { step: "queued" | "processing" };

const STEPS = [
  { step: "uploading", label: "Upload" },
  { step: "queued", label: "Wait for a free worker" },
  { step: "processing", label: "Process" },
] as const;

function useSeconds(): number {
  const [seconds, setSeconds] = React.useState(0);
  React.useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return seconds;
}

export function JobProgress({ progress, onCancel }: { progress: Progress; onCancel: () => void }) {
  const seconds = useSeconds();
  const current = STEPS.findIndex((s) => s.step === progress.step);
  const percent =
    progress.step === "uploading"
      ? Math.round(((progress.file - 1 + progress.fraction) / progress.files) * 100)
      : null;

  return (
    <div
      data-testid="job-progress"
      data-step={progress.step}
      className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 shadow-sm space-y-4"
    >
      <ol className="space-y-2 text-sm" aria-live="polite">
        {STEPS.map(({ step, label }, index) => (
          <li
            key={step}
            aria-current={index === current ? "step" : undefined}
            className={cn("flex items-center gap-2", index > current && "text-zinc-400")}
          >
            {index < current ? (
              <Check className="w-4 h-4 text-emerald-600" />
            ) : index === current ? (
              <Loader2 className="w-4 h-4 animate-spin text-brand-600" />
            ) : (
              <span className="w-4 h-4 rounded-full border border-zinc-300 dark:border-zinc-700" />
            )}
            {label}
            {index === current && progress.step === "uploading" && progress.files > 1
              ? ` (file ${progress.file} of ${progress.files})`
              : ""}
          </li>
        ))}
      </ol>
      {percent !== null && (
        <div
          role="progressbar"
          aria-label="Upload"
          aria-valuenow={percent}
          aria-valuemin={0}
          aria-valuemax={100}
          className="w-full bg-zinc-100 dark:bg-zinc-800 rounded-full h-2.5 overflow-hidden"
        >
          <div className="h-2.5 rounded-full bg-brand-600 transition-all" style={{ width: `${percent}%` }} />
        </div>
      )}
      <div className="flex items-center justify-between">
        <span className="text-xs text-zinc-500">
          {percent !== null ? `${percent}% • ` : ""}
          {seconds} s
        </span>
        <Button type="button" variant="outline" size="sm" onClick={onCancel} className="gap-1.5">
          <Ban className="w-3.5 h-3.5" />
          Cancel
        </Button>
      </div>
    </div>
  );
}

export interface Problem {
  message: string;
  code?: string;
  correlationId?: string | null;
}

const ENDED: Partial<Record<JobStatus, string>> = {
  cancelled: "The job was cancelled.",
  expired: "The result has expired and was deleted.",
};

/** The message for a job that ended without a result. */
export function endedProblem(status: JobStatus, error?: Problem | null): Problem {
  return error ?? { message: ENDED[status] ?? "The document could not be processed." };
}

export function JobProblem({ problem, onRetry }: { problem: Problem; onRetry: () => void }) {
  return (
    <div className="space-y-3">
      <Alert message={problem.message} help={errorHelp(problem.code)} code={problem.code} />
      {problem.correlationId && (
        <p className="text-[11px] text-zinc-500">Reference for support: {problem.correlationId}</p>
      )}
      <Button type="button" size="sm" onClick={onRetry} className="gap-1.5">
        <RefreshCw className="w-3.5 h-3.5" />
        Change settings and try again
      </Button>
    </div>
  );
}
