"use client";

import * as React from "react";
import {
  Sparkles,
  PieChart,
  RefreshCw,
  X,
  HardDrive,
  Layers,
  Image as ImageIcon,
  Type,
} from "lucide-react";
import { apiClient } from "@/lib/api/client";
import {
  OptimizationAnalysisResponse,
  OptimizationOpportunity,
} from "@/lib/api/types";
import { Button } from "@/components/ui/button";

export interface OptimizationAnalysisPanelProps {
  fileId: string;
  filename: string;
  onClose: () => void;
}

export function OptimizationAnalysisPanel({
  fileId,
  filename,
  onClose,
}: OptimizationAnalysisPanelProps) {
  const [analysis, setAnalysis] =
    React.useState<OptimizationAnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = React.useState<boolean>(true);
  const [error, setError] = React.useState<string | null>(null);

  const [version, setVersion] = React.useState(0);
  const refresh = () => {
    setIsLoading(true);
    setError(null);
    setVersion((v) => v + 1);
  };

  React.useEffect(() => {
    let active = true;
    apiClient
      .analyzeOptimization(fileId)
      .then((data) => {
        if (!active) return;
        setAnalysis(data);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Optimization analysis failed.");
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [fileId, version]);

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
  };

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-md p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b border-zinc-100 dark:border-zinc-800">
        <div className="flex items-center gap-2">
          <PieChart className="w-5 h-5 text-amber-500" />
          <div>
            <h3 className="font-semibold text-zinc-900 dark:text-zinc-100 text-sm">
              Document Optimization Breakdown
            </h3>
            <span className="text-xs text-zinc-500">{filename}</span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={refresh}
            disabled={isLoading}
            className="h-8 gap-1"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-md text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-200"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
      </div>

      {isLoading && (
        <div className="py-8 text-center text-xs text-zinc-500 animate-pulse">
          Accounting streams, images, fonts, uncompressed blocks & xref tables...
        </div>
      )}

      {error && (
        <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900 text-xs text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {analysis && !isLoading && (
        <div className="space-y-6">
          {/* Summary Box */}
          <div className="p-4 rounded-xl bg-amber-50/50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/50">
            <span className="text-xs font-semibold uppercase tracking-wider text-amber-800 dark:text-amber-300 block mb-1">
              Assessment Summary
            </span>
            <p className="text-xs text-zinc-700 dark:text-zinc-300">
              {analysis.summary}
            </p>
          </div>

          {/* Metric Tiles */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800">
              <div className="flex items-center gap-1.5 text-zinc-500 mb-1">
                <HardDrive className="w-3.5 h-3.5" />
                <span className="text-xs">File Size</span>
              </div>
              <span className="text-sm font-bold text-zinc-800 dark:text-zinc-200">
                {formatBytes(analysis.fileSizeBytes)}
              </span>
            </div>

            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800">
              <div className="flex items-center gap-1.5 text-zinc-500 mb-1">
                <ImageIcon className="w-3.5 h-3.5" />
                <span className="text-xs">Image Streams</span>
              </div>
              <span className="text-sm font-bold text-zinc-800 dark:text-zinc-200">
                {analysis.imageCount} ({formatBytes(analysis.estimatedImageBytes)})
              </span>
            </div>

            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800">
              <div className="flex items-center gap-1.5 text-zinc-500 mb-1">
                <Layers className="w-3.5 h-3.5" />
                <span className="text-xs">Streams</span>
              </div>
              <span className="text-sm font-bold text-zinc-800 dark:text-zinc-200">
                {analysis.streamCount} ({analysis.uncompressedStreamCount} raw)
              </span>
            </div>

            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800">
              <div className="flex items-center gap-1.5 text-zinc-500 mb-1">
                <Type className="w-3.5 h-3.5" />
                <span className="text-xs">Fonts</span>
              </div>
              <span className="text-sm font-bold text-zinc-800 dark:text-zinc-200">
                {analysis.fontCount} ({analysis.embeddedFontCount} embedded)
              </span>
            </div>
          </div>

          {/* Grounded Opportunities List */}
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-500 mb-2">
              Actionable Opportunities ({analysis.opportunities.length})
            </h4>

            {analysis.opportunities.length === 0 ? (
              <p className="text-xs text-zinc-500 italic p-4 text-center rounded-lg border border-dashed border-zinc-200 dark:border-zinc-800">
                No major optimization opportunities detected. The document structure is already streamlined.
              </p>
            ) : (
              <div className="space-y-2">
                {analysis.opportunities.map((opp: OptimizationOpportunity, idx: number) => (
                  <div
                    key={idx}
                    className="p-3.5 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/30 text-xs space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-zinc-900 dark:text-zinc-100">
                          {opp.category}
                        </span>
                        <span
                          className={`text-[10px] uppercase font-bold px-1.5 py-0.5 rounded ${
                            opp.impact === "High"
                              ? "bg-red-100 text-red-800 dark:bg-red-950/40 dark:text-red-300"
                              : opp.impact === "Medium"
                              ? "bg-amber-100 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
                              : opp.impact === "Notice"
                              ? "bg-blue-100 text-blue-800 dark:bg-blue-950/40 dark:text-blue-300"
                              : "bg-zinc-100 text-zinc-800 dark:bg-zinc-800 dark:text-zinc-300"
                          }`}
                        >
                          {opp.impact} Impact
                        </span>
                      </div>
                      {opp.estimatedSavingsBytes > 0 && (
                        <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                          ~{formatBytes(opp.estimatedSavingsBytes)} savings
                        </span>
                      )}
                    </div>
                    <p className="text-zinc-600 dark:text-zinc-400">{opp.description}</p>
                    <div className="flex items-center gap-1.5 text-zinc-700 dark:text-zinc-300 pt-0.5">
                      <Sparkles className="w-3.5 h-3.5 text-amber-500 shrink-0" />
                      <span>{opp.recommendation}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
