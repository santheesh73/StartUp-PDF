"use client";

import * as React from "react";
import {
  GitCompare,
  FileText,
  Upload,
  CheckCircle2,
  AlertTriangle,
  Download,
  Plus,
  Minus,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { DocumentComparisonResponse, PageComparison } from "@/lib/schemas/security";

export interface ComparePdfWorkspaceProps {
  primaryFileId: string;
  primaryFilename: string;
  onComparisonComplete?: (report: DocumentComparisonResponse) => void;
  disabled?: boolean;
}

export function ComparePdfWorkspace({
  primaryFileId,
  primaryFilename,
  onComparisonComplete,
  disabled = false,
}: ComparePdfWorkspaceProps) {
  const [doc2FileId, setDoc2FileId] = React.useState<string | null>(null);
  const [doc2Filename, setDoc2Filename] = React.useState<string | null>(null);
  const [isUploadingSecond, setIsUploadingSecond] = React.useState(false);

  const [isComparing, setIsComparing] = React.useState(false);
  const [comparisonError, setComparisonError] = React.useState<string | null>(null);
  const [comparisonReport, setComparisonReport] = React.useState<DocumentComparisonResponse | null>(null);
  const [selectedPageIndex, setSelectedPageIndex] = React.useState(0);

  // Handle second file selection & upload
  const handleSecondFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    try {
      setIsUploadingSecond(true);
      setComparisonError(null);
      const res = await apiClient.uploadFile(file, file.name);
      setDoc2FileId(res.fileId);
      setDoc2Filename(file.name);
    } catch (err) {
      setComparisonError(err instanceof Error ? err.message : "Failed to upload comparison file.");
    } finally {
      setIsUploadingSecond(false);
    }
  };

  // Run Document Comparison
  const handleExecuteComparison = async () => {
    if (!doc2FileId) {
      setComparisonError("Please upload or select a second PDF document to compare.");
      return;
    }

    try {
      setIsComparing(true);
      setComparisonError(null);

      const report = await apiClient.compareDocuments({
        doc1FileId: primaryFileId,
        doc2FileId,
        doc1Filename: primaryFilename,
        doc2Filename: doc2Filename || "revised.pdf",
      });

      setComparisonReport(report);
      setSelectedPageIndex(0);

      if (onComparisonComplete) {
        onComparisonComplete(report);
      }
    } catch (err) {
      setComparisonError(err instanceof Error ? err.message : "Document comparison failed.");
    } finally {
      setIsComparing(false);
    }
  };

  const currentPage: PageComparison | undefined = comparisonReport?.pages[selectedPageIndex];

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b border-zinc-100 dark:border-zinc-800">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-indigo-50 dark:bg-indigo-950/40 text-indigo-600 dark:text-indigo-400">
            <GitCompare className="w-5 h-5" />
          </div>
          <div>
            <h3 className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
              PDF Document Comparison
            </h3>
            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              Side-by-side structural and line-by-line extractable text delta analysis.
            </p>
          </div>
        </div>
      </div>

      {/* Dual Document Selection Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Document 1 (Primary) */}
        <div className="p-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/20 space-y-2">
          <div className="flex items-center justify-between text-xs font-semibold text-zinc-600 dark:text-zinc-400">
            <span>Original Document (Doc 1)</span>
            <span className="text-[10px] px-2 py-0.5 rounded bg-zinc-200/60 dark:bg-zinc-700/60 text-zinc-700 dark:text-zinc-300">
              Baseline
            </span>
          </div>
          <div className="flex items-center gap-2 text-xs font-medium text-zinc-900 dark:text-zinc-100">
            <FileText className="w-4 h-4 text-brand-600 shrink-0" />
            <span className="truncate">{primaryFilename}</span>
          </div>
          <p className="text-[11px] text-zinc-400 font-mono truncate">ID: {primaryFileId}</p>
        </div>

        {/* Document 2 (Comparison Target) */}
        <div className="p-4 rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 space-y-2">
          <div className="flex items-center justify-between text-xs font-semibold text-zinc-600 dark:text-zinc-400">
            <span>Revised Document (Doc 2)</span>
            {doc2FileId && (
              <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 font-medium">
                Loaded
              </span>
            )}
          </div>

          {doc2Filename ? (
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-medium text-zinc-900 dark:text-zinc-100">
                <FileText className="w-4 h-4 text-indigo-600 shrink-0" />
                <span className="truncate">{doc2Filename}</span>
              </div>
              <label className="text-[11px] text-brand-600 hover:text-brand-700 cursor-pointer font-medium">
                Change
                <input
                  type="file"
                  accept=".pdf"
                  onChange={handleSecondFileUpload}
                  className="hidden"
                  disabled={disabled || isUploadingSecond}
                />
              </label>
            </div>
          ) : (
            <label className="flex items-center justify-center gap-2 p-3 rounded-lg border border-dashed border-zinc-200 dark:border-zinc-800 hover:bg-zinc-50 dark:hover:bg-zinc-800/40 cursor-pointer transition-colors text-xs text-zinc-600 dark:text-zinc-400">
              <Upload className="w-3.5 h-3.5" />
              <span>{isUploadingSecond ? "Uploading..." : "Select Revised PDF to Compare"}</span>
              <input
                type="file"
                accept=".pdf"
                onChange={handleSecondFileUpload}
                className="hidden"
                disabled={disabled || isUploadingSecond}
              />
            </label>
          )}
        </div>
      </div>

      {/* Execute Comparison Action */}
      {!comparisonReport && (
        <div className="pt-2">
          <Button
            onClick={handleExecuteComparison}
            disabled={disabled || isComparing || !doc2FileId}
            className="w-full bg-indigo-600 hover:bg-indigo-700 text-white text-xs h-10 font-semibold gap-2"
          >
            <GitCompare className="w-4 h-4" />
            {isComparing ? "Comparing Documents..." : "Compare Documents"}
          </Button>
        </div>
      )}

      {/* Error Display */}
      {comparisonError && (
        <div className="flex items-start gap-2 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/60 text-xs text-rose-800 dark:text-rose-300">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-rose-600" />
          <span>{comparisonError}</span>
        </div>
      )}

      {/* Comparison Results Card */}
      {comparisonReport && (
        <div className="space-y-6 pt-2">
          {/* Executive Overview Header */}
          <div className="p-4 rounded-xl bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="text-xl font-bold text-zinc-900 dark:text-zinc-100">
                  {comparisonReport.overallSimilarityPercent}%
                </span>
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-indigo-100 dark:bg-indigo-950/80 text-indigo-800 dark:text-indigo-300">
                  Similarity Score
                </span>
              </div>

              {/* Download Report Button */}
              <Button
                size="sm"
                variant="outline"
                onClick={() => apiClient.downloadJobOutput(comparisonReport.reportFileId)}
                className="text-xs gap-1.5"
              >
                <Download className="w-3.5 h-3.5 text-brand-600" />
                Download Comparison Report PDF
              </Button>
            </div>

            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              {comparisonReport.summary}
            </p>

            {/* Quick Metrics Badges */}
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="px-2 py-0.5 rounded bg-emerald-100 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 font-medium">
                {comparisonReport.identicalPagesCount} Identical Page(s)
              </span>
              <span className="px-2 py-0.5 rounded bg-amber-100 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 font-medium">
                {comparisonReport.modifiedPagesCount} Modified Page(s)
              </span>
              {comparisonReport.addedPagesCount > 0 && (
                <span className="px-2 py-0.5 rounded bg-blue-100 dark:bg-blue-950/60 text-blue-800 dark:text-blue-300 font-medium">
                  +{comparisonReport.addedPagesCount} Added Page(s)
                </span>
              )}
              {comparisonReport.removedPagesCount > 0 && (
                <span className="px-2 py-0.5 rounded bg-rose-100 dark:bg-rose-950/60 text-rose-800 dark:text-rose-300 font-medium">
                  -{comparisonReport.removedPagesCount} Removed Page(s)
                </span>
              )}
            </div>
          </div>

          {/* Page-by-Page Difference Navigator */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold text-zinc-800 dark:text-zinc-200">
                Page Audit Explorer
              </label>
              <div className="flex gap-1 overflow-x-auto max-w-full pb-1">
                {comparisonReport.pages.map((p, idx) => {
                  const statusColors =
                    p.status === "identical"
                      ? "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400"
                      : p.status === "modified"
                      ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                      : p.status === "added"
                      ? "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300"
                      : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300";

                  return (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => setSelectedPageIndex(idx)}
                      className={`text-xs px-2.5 py-1 rounded-md font-medium transition-all ${
                        selectedPageIndex === idx
                          ? "ring-2 ring-indigo-600 font-bold"
                          : ""
                      } ${statusColors}`}
                    >
                      P.{p.pageNumberDoc2 ?? p.pageNumberDoc1 ?? idx + 1}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Selected Page Details View */}
            {currentPage && (
              <div className="p-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-zinc-100 dark:border-zinc-800">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-xs text-zinc-800 dark:text-zinc-200">
                      Page {currentPage.pageNumberDoc1 ?? "-"} → {currentPage.pageNumberDoc2 ?? "-"}
                    </span>
                    <span
                      className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                        currentPage.status === "identical"
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                          : currentPage.status === "modified"
                          ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                          : "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300"
                      }`}
                    >
                      {currentPage.status.toUpperCase()} ({currentPage.similarityPercent}% similarity)
                    </span>
                  </div>

                  {/* Dimension Delta */}
                  {currentPage.dimensionDiff.hasDimensionChange && (
                    <span className="text-[11px] text-amber-600 dark:text-amber-400 font-medium">
                      Dimensions changed: ΔW={currentPage.dimensionDiff.deltaWidth}pt, ΔH=
                      {currentPage.dimensionDiff.deltaHeight}pt
                    </span>
                  )}
                </div>

                {/* Text Differences List */}
                {currentPage.textDiffs.length > 0 ? (
                  <div className="space-y-1.5 font-mono text-xs max-h-80 overflow-y-auto p-2 rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800">
                    {currentPage.textDiffs.map((diff, diffIdx) => {
                      if (diff.diffType === "added") {
                        return (
                          <div
                            key={diffIdx}
                            className="flex items-start gap-2 p-1.5 rounded bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-300"
                          >
                            <Plus className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                            <span>{diff.newText}</span>
                          </div>
                        );
                      }
                      if (diff.diffType === "removed") {
                        return (
                          <div
                            key={diffIdx}
                            className="flex items-start gap-2 p-1.5 rounded bg-rose-50 dark:bg-rose-950/40 text-rose-800 dark:text-rose-300"
                          >
                            <Minus className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5" />
                            <span className="line-through">{diff.oldText}</span>
                          </div>
                        );
                      }
                      if (diff.diffType === "modified") {
                        return (
                          <div
                            key={diffIdx}
                            className="p-1.5 rounded bg-amber-50 dark:bg-amber-950/40 text-amber-900 dark:text-amber-200 space-y-1"
                          >
                            <div className="flex items-start gap-2 text-rose-700 dark:text-rose-400">
                              <Minus className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                              <span className="line-through">{diff.oldText}</span>
                            </div>
                            <div className="flex items-start gap-2 text-emerald-700 dark:text-emerald-400">
                              <Plus className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                              <span>{diff.newText}</span>
                            </div>
                          </div>
                        );
                      }
                      return (
                        <div key={diffIdx} className="p-1 text-zinc-500 pl-6">
                          {diff.oldText || diff.newText}
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="p-4 text-center text-xs text-zinc-500 flex items-center justify-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                    <span>No extractable text differences detected on this page.</span>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
