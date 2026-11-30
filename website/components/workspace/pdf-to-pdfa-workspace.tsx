"use client";

import * as React from "react";
import {
  Archive,
  CheckCircle2,
  XCircle,
  Download,
  AlertTriangle,
  ShieldCheck,
} from "lucide-react";
import { apiClient } from "@/lib/api/client";
import {
  PdfAConformanceLevel,
  PdfAValidationReport,
} from "@/lib/api/types";
import { Button } from "@/components/ui/button";

export interface PdfToPdfaWorkspaceProps {
  fileId: string;
  filename: string;
  disabled?: boolean;
}

export function PdfToPdfaWorkspace({
  fileId,
  filename,
  disabled = false,
}: PdfToPdfaWorkspaceProps) {
  const [conformanceLevel, setConformanceLevel] =
    React.useState<PdfAConformanceLevel>("PDF/A-1b");
  const [isProcessing, setIsProcessing] = React.useState<boolean>(false);
  const [error, setError] = React.useState<string | null>(null);
  const [validationReport, setValidationReport] =
    React.useState<PdfAValidationReport | null>(null);
  const [outputFileId, setOutputFileId] = React.useState<string | null>(null);
  const [outputFilename, setOutputFilename] = React.useState<string | null>(null);

  const handleConvert = async () => {
    if (!fileId) return;
    setIsProcessing(true);
    setError(null);

    try {
      const res = await apiClient.convertPdfA(fileId, conformanceLevel);
      setValidationReport(res.validation);
      setOutputFileId(res.outputFileId);
      setOutputFilename(res.filename);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "PDF/A archival conversion failed.";
      setError(msg);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleDownload = async () => {
    if (!outputFileId) return;
    try {
      const dl = await apiClient.downloadFile(outputFileId, {
        overrideFilename:
          outputFilename || `${filename.replace(/\.pdf$/i, "")}_pdfa.pdf`,
      });
      apiClient.triggerBrowserDownload(dl);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Download failed.";
      setError(msg);
    }
  };

  return (
    <div className="space-y-6">
      {/* Target Profile Card */}
      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <Archive className="w-5 h-5 text-indigo-500" />
          <h3 className="font-semibold text-zinc-900 dark:text-zinc-100">
            Target Archival Standard (ISO 19005)
          </h3>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-6">
          <button
            type="button"
            disabled={disabled || isProcessing}
            onClick={() => setConformanceLevel("PDF/A-1b")}
            className={`p-4 rounded-xl border text-left transition-all ${
              conformanceLevel === "PDF/A-1b"
                ? "border-indigo-500 bg-indigo-50/50 dark:bg-indigo-950/20 ring-1 ring-indigo-500"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300"
            }`}
          >
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                PDF/A-1b
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-indigo-100 dark:bg-indigo-900/40 text-indigo-800 dark:text-indigo-300 font-medium">
                Universal
              </span>
            </div>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              ISO 19005-1 Level B. Visual appearance preservation, sRGB OutputIntent, strict XMP metadata.
            </p>
          </button>

          <button
            type="button"
            disabled={disabled || isProcessing}
            onClick={() => setConformanceLevel("PDF/A-2b")}
            className={`p-4 rounded-xl border text-left transition-all ${
              conformanceLevel === "PDF/A-2b"
                ? "border-indigo-500 bg-indigo-50/50 dark:bg-indigo-950/20 ring-1 ring-indigo-500"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300"
            }`}
          >
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                PDF/A-2b
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-300 font-medium">
                ISO 32000-1
              </span>
            </div>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              ISO 19005-2 Level B. Supports transparency effects, layers, and JPEG2000 image streams.
            </p>
          </button>

          <button
            type="button"
            disabled={disabled || isProcessing}
            onClick={() => setConformanceLevel("PDF/A-3b")}
            className={`p-4 rounded-xl border text-left transition-all ${
              conformanceLevel === "PDF/A-3b"
                ? "border-indigo-500 bg-indigo-50/50 dark:bg-indigo-950/20 ring-1 ring-indigo-500"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300"
            }`}
          >
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                PDF/A-3b
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-purple-100 dark:bg-purple-900/40 text-purple-800 dark:text-purple-300 font-medium">
                Attachments
              </span>
            </div>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              ISO 19005-3 Level B. Permits embedded files, structured XML invoices (ZUGFeRD), and source archives.
            </p>
          </button>
        </div>

        <Button
          type="button"
          onClick={handleConvert}
          disabled={disabled || isProcessing}
          className="w-full sm:w-auto"
        >
          {isProcessing ? "Converting to PDF/A..." : "Execute Archival Conversion"}
        </Button>
      </div>

      {/* Error Message */}
      {error && (
        <div className="p-4 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900 text-xs text-red-800 dark:text-red-300 flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Standards Validation Report Card */}
      {validationReport && (
        <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-indigo-600" />
              <h3 className="font-semibold text-zinc-900 dark:text-zinc-100">
                ISO 19005 Standards Validation Report
              </h3>
            </div>
            {outputFileId && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleDownload}
                className="gap-1.5"
              >
                <Download className="w-4 h-4 text-indigo-600" />
                Download PDF/A
              </Button>
            )}
          </div>

          <div className="flex items-center gap-3">
            <span
              className={`text-xs px-2.5 py-1 rounded-full font-bold uppercase tracking-wider ${
                validationReport.isCompliant
                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                  : "bg-red-100 text-red-800 dark:bg-red-950/40 dark:text-red-300"
              }`}
            >
              Verdict: {validationReport.status}
            </span>
            <span className="text-xs text-zinc-500">
              Validated against: {validationReport.conformanceLevel}
            </span>
          </div>

          {/* Granular Rules Table */}
          <div className="divide-y divide-zinc-100 dark:divide-zinc-800 border border-zinc-200 dark:border-zinc-800 rounded-lg overflow-hidden">
            {validationReport.checks.map((check, i) => (
              <div
                key={i}
                className="p-3 text-xs flex items-start gap-3 bg-zinc-50/50 dark:bg-zinc-800/30"
              >
                {check.passed ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                ) : (
                  <XCircle className="w-4 h-4 text-red-500 shrink-0 mt-0.5" />
                )}
                <div className="flex-1 space-y-0.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                      {check.rule}: {check.description}
                    </span>
                    <span
                      className={`text-[10px] uppercase font-bold px-1.5 py-0.5 rounded ${
                        check.passed
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                          : "bg-red-100 text-red-800 dark:bg-red-950/40 dark:text-red-300"
                      }`}
                    >
                      {check.passed ? "Pass" : check.severity}
                    </span>
                  </div>
                  <p className="text-zinc-600 dark:text-zinc-400">
                    {check.message}
                  </p>
                </div>
              </div>
            ))}
          </div>

          {validationReport.warnings.length > 0 && (
            <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-xs text-amber-800 dark:text-amber-300 space-y-1">
              <span className="font-semibold block">Conformance Warnings:</span>
              {validationReport.warnings.map((w, i) => (
                <p key={i}>• {w}</p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
