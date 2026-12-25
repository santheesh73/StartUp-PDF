"use client";

import * as React from "react";
import { AlertTriangle, CheckCircle2, Download, Loader2, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/types";
import { errorHelp } from "@/lib/error-help";
import { describeResult, resultWarnings } from "@/lib/job-result";
import { JobResult } from "@/lib/schemas/job";
import { Alert } from "./alert";
import { formatFileSize } from "./format";
import { Problem } from "./job-progress";

export interface JobResultCardProps {
  jobId: string;
  toolId: string;
  result: JobResult;
  onReset: () => void;
}

export function JobResultCard({ jobId, toolId, result, onReset }: JobResultCardProps) {
  const [isDownloading, setIsDownloading] = React.useState(false);
  const [problem, setProblem] = React.useState<Problem | null>(null);
  const warnings = resultWarnings(result);
  const rows = [
    { label: "File", value: result.filename },
    { label: "Size", value: formatFileSize(result.sizeBytes) },
    ...describeResult(toolId, result),
  ];

  const download = async () => {
    setIsDownloading(true);
    setProblem(null);
    try {
      apiClient.triggerBrowserDownload(
        await apiClient.downloadJobOutput(jobId, { overrideFilename: result.filename })
      );
    } catch (err: unknown) {
      setProblem({
        message: err instanceof Error ? err.message : "The download failed.",
        code: err instanceof ApiError ? err.code : undefined,
      });
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <div
      data-testid="job-result"
      className="rounded-xl border border-emerald-200 dark:border-emerald-900/60 bg-emerald-50/40 dark:bg-emerald-950/20 p-6 shadow-sm space-y-6"
    >
      <div className="flex items-center gap-4" role="status">
        <div className="p-3 rounded-full bg-emerald-100 dark:bg-emerald-900/50 text-emerald-600 dark:text-emerald-400 flex-shrink-0">
          <CheckCircle2 className="w-6 h-6" />
        </div>
        <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100">Your file is ready</h2>
      </div>

      <dl className="rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 px-4 py-2 text-xs divide-y divide-zinc-100 dark:divide-zinc-800">
        {rows.map((row) => (
          <div key={row.label} className="flex justify-between gap-4 py-2">
            <dt className="text-zinc-500 flex-shrink-0">{row.label}</dt>
            <dd className="font-semibold text-zinc-900 dark:text-zinc-100 text-right break-words min-w-0">
              {row.value}
            </dd>
          </div>
        ))}
      </dl>

      {warnings.length > 0 && (
        <div className="flex items-start gap-2 p-3 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-xs text-amber-900 dark:text-amber-200">
          <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <ul className="space-y-1" aria-label="Notes about the result">
            {warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      {problem && <Alert message={problem.message} help={errorHelp(problem.code)} code={problem.code} />}

      <p className="text-xs text-zinc-500">
        Download it now. It is deleted from our server about 60 minutes after it was created.
      </p>

      <div className="flex flex-col sm:flex-row items-center gap-3">
        <Button
          type="button"
          disabled={isDownloading}
          onClick={download}
          className="w-full sm:w-auto h-11 px-6 font-semibold gap-2 bg-emerald-600 hover:bg-emerald-700"
        >
          {isDownloading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
          Download
        </Button>
        <Button type="button" variant="outline" onClick={onReset} className="w-full sm:w-auto h-11 gap-1.5">
          <RotateCcw className="w-3.5 h-3.5" />
          Process another file
        </Button>
      </div>
    </div>
  );
}
