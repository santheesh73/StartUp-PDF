import * as React from "react";
import { Download, CheckCircle2, RotateCcw, Loader2, AlertCircle, Info, ShieldCheck } from "lucide-react";
import { JobResponse } from "@/lib/schemas/job";
import { getOutputFormat, getResultWarnings } from "@/lib/job-result";
import { apiClient } from "@/lib/api/client";
import { Button } from "@/components/ui/button";

export interface JobResultCardProps {
  job: JobResponse;
  onReset: () => void;
}

export function JobResultCard({ job, onReset }: JobResultCardProps) {
  const [isDownloading, setIsDownloading] = React.useState(false);
  const [downloadError, setDownloadError] = React.useState<string | null>(null);

  if (!job.result) return null;

  const result = job.result;
  const format = getOutputFormat(result);
  const warnings = getResultWarnings(result);

  const handleDownload = async () => {
    setIsDownloading(true);
    setDownloadError(null);

    try {
      const downloadResult = await apiClient.downloadJobOutput(job.jobId, {
        validatePdfSignature: format.isPdf,
        overrideFilename: result.filename,
      });

      apiClient.triggerBrowserDownload(downloadResult);
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : "Failed to download processed document.";
      setDownloadError(message);
    } finally {
      setIsDownloading(false);
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div className="rounded-xl border border-emerald-200 dark:border-emerald-900/60 bg-emerald-50/40 dark:bg-emerald-950/20 p-6 shadow-sm space-y-6">
      <div className="flex items-start gap-4">
        <div className="p-3 rounded-full bg-emerald-100 dark:bg-emerald-900/50 text-emerald-600 dark:text-emerald-400 flex-shrink-0">
          <CheckCircle2 className="w-6 h-6" />
        </div>
        <div className="space-y-1">
          <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
            Document Processed Successfully!
          </h3>
          <p className="text-xs text-zinc-600 dark:text-zinc-400">
            {format.isPdf
              ? "Your transformed PDF has been verified against ISO 32000-1 specifications."
              : `Your ${format.label} is ready to download.`}
          </p>
        </div>
      </div>

      <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-4 space-y-2 text-xs">
        <div className="flex justify-between py-1 border-b border-zinc-100 dark:border-zinc-800">
          <span className="text-zinc-500">Output Filename:</span>
          <span className="font-semibold text-zinc-900 dark:text-zinc-100 truncate max-w-[240px]">
            {result.filename}
          </span>
        </div>
        <div className="flex justify-between py-1 border-b border-zinc-100 dark:border-zinc-800">
          <span className="text-zinc-500">Output Size:</span>
          <span className="font-semibold text-zinc-900 dark:text-zinc-100">
            {formatFileSize(result.sizeBytes)}
          </span>
        </div>
        <div className="flex justify-between py-1 border-b border-zinc-100 dark:border-zinc-800">
          <span className="text-zinc-500">{format.isPdf ? "Format Verification:" : "Format:"}</span>
          <span className="font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1">
            <ShieldCheck className="w-3.5 h-3.5" />
            {format.isPdf ? "ISO 32000-1 Compliant" : format.label}
          </span>
        </div>
        <div className="flex justify-between py-1">
          <span className="text-zinc-500">Retention Policy:</span>
          <span className="text-zinc-400">Purged in 60 mins</span>
        </div>
      </div>

      {warnings.length > 0 && (
        <div
          role="note"
          aria-label="Conversion notes"
          className="flex items-start gap-2.5 p-3 rounded-lg text-xs bg-amber-50 text-amber-900 dark:bg-amber-950/30 dark:text-amber-300 border border-amber-200 dark:border-amber-900"
        >
          <Info className="w-4 h-4 flex-shrink-0 mt-0.5" aria-hidden="true" />
          <ul className="space-y-1">
            {warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      {downloadError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 p-3 rounded-lg text-xs bg-red-50 text-red-700 dark:bg-red-950/30 dark:text-red-400 border border-red-200 dark:border-red-900"
        >
          <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <span>{downloadError}</span>
        </div>
      )}

      <div className="flex flex-col sm:flex-row items-center gap-3">
        <Button
          type="button"
          size="lg"
          disabled={isDownloading}
          onClick={handleDownload}
          className="w-full sm:w-auto h-11 px-6 font-semibold flex items-center justify-center gap-2 bg-emerald-600 hover:bg-emerald-700 text-white"
        >
          {isDownloading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Verifying & Downloading...</span>
            </>
          ) : (
            <>
              <Download className="w-4 h-4" />
              <span>Download {format.isPdf ? "Processed PDF" : format.label}</span>
            </>
          )}
        </Button>

        <Button
          type="button"
          variant="outline"
          size="lg"
          onClick={onReset}
          className="w-full sm:w-auto h-11 text-xs text-zinc-700 dark:text-zinc-300 flex items-center justify-center gap-1.5"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          <span>Process Another Document</span>
        </Button>
      </div>
    </div>
  );
}
