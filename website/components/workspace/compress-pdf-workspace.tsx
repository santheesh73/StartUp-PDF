"use client";

import * as React from "react";
import {
  Zap,
  ShieldAlert,
  CheckCircle2,
  Download,
  AlertTriangle,
  Sliders,
  Sparkles,
} from "lucide-react";
import { apiClient } from "@/lib/api/client";
import {
  CompressionParameters,
  CompressionProfile,
  CompressionReport,
} from "@/lib/api/types";
import { Button } from "@/components/ui/button";

export interface CompressPdfWorkspaceProps {
  fileId: string;
  filename: string;
  disabled?: boolean;
}

export function CompressPdfWorkspace({
  fileId,
  filename,
  disabled = false,
}: CompressPdfWorkspaceProps) {
  const [profile, setProfile] = React.useState<CompressionProfile>("recommended");
  const [compressionLevel, setCompressionLevel] = React.useState<number>(9);
  const [downsampleImages, setDownsampleImages] = React.useState<boolean>(true);
  const [targetDpi, setTargetDpi] = React.useState<number>(150);
  const [imageQuality, setImageQuality] = React.useState<number>(75);
  const [stripMetadata, setStripMetadata] = React.useState<boolean>(false);
  const [removeUnusedObjects, setRemoveUnusedObjects] = React.useState<boolean>(true);

  const [isProcessing, setIsProcessing] = React.useState<boolean>(false);
  const [error, setError] = React.useState<string | null>(null);
  const [report, setReport] = React.useState<CompressionReport | null>(null);
  const [outputFileId, setOutputFileId] = React.useState<string | null>(null);
  const [outputFilename, setOutputFilename] = React.useState<string | null>(null);

  const handleCompress = async () => {
    if (!fileId) return;
    setIsProcessing(true);
    setError(null);

    const params: CompressionParameters = {
      profile,
      compressionLevel,
      downsampleImages,
      targetDpi,
      imageQuality,
      stripMetadata,
      removeUnusedObjects,
    };

    try {
      const res = await apiClient.compressPdf(fileId, params);
      setReport(res.report);
      setOutputFileId(res.outputFileId);
      setOutputFilename(res.filename);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "PDF compression failed.";
      setError(msg);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleDownload = async () => {
    if (!outputFileId) return;
    try {
      const dl = await apiClient.downloadFile(outputFileId, {
        overrideFilename: outputFilename || `${filename.replace(/\.pdf$/i, "")}_compressed.pdf`,
      });
      apiClient.triggerBrowserDownload(dl);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Download failed.";
      setError(msg);
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
  };

  return (
    <div className="space-y-6">
      {/* Profile Selection Card */}
      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <Zap className="w-5 h-5 text-amber-500" />
          <h3 className="font-semibold text-zinc-900 dark:text-zinc-100">
            Compression Profiles
          </h3>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-6">
          <button
            type="button"
            disabled={disabled || isProcessing}
            onClick={() => setProfile("recommended")}
            className={`p-4 rounded-xl border text-left transition-all ${
              profile === "recommended"
                ? "border-amber-500 bg-amber-50/50 dark:bg-amber-950/20 ring-1 ring-amber-500"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300"
            }`}
          >
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                Recommended
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300 font-medium">
                Balanced
              </span>
            </div>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              Optimal stream deflation, duplicate resource deduplication, and orphan object pruning.
            </p>
          </button>

          <button
            type="button"
            disabled={disabled || isProcessing}
            onClick={() => setProfile("high_quality")}
            className={`p-4 rounded-xl border text-left transition-all ${
              profile === "high_quality"
                ? "border-amber-500 bg-amber-50/50 dark:bg-amber-950/20 ring-1 ring-amber-500"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300"
            }`}
          >
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                High Quality
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-300 font-medium">
                Lossless
              </span>
            </div>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              Zero visual degradation. Preserves original image resolutions, fonts, and metadata.
            </p>
          </button>

          <button
            type="button"
            disabled={disabled || isProcessing}
            onClick={() => setProfile("maximum")}
            className={`p-4 rounded-xl border text-left transition-all ${
              profile === "maximum"
                ? "border-amber-500 bg-amber-50/50 dark:bg-amber-950/20 ring-1 ring-amber-500"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300"
            }`}
          >
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                Maximum Compression
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-red-100 dark:bg-red-900/40 text-red-800 dark:text-red-300 font-medium">
                Smallest Size
              </span>
            </div>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              Aggressive stream deflate, downsamples images to 96 DPI, and prunes unused metadata.
            </p>
          </button>

          <button
            type="button"
            disabled={disabled || isProcessing}
            onClick={() => setProfile("custom")}
            className={`p-4 rounded-xl border text-left transition-all ${
              profile === "custom"
                ? "border-amber-500 bg-amber-50/50 dark:bg-amber-950/20 ring-1 ring-amber-500"
                : "border-zinc-200 dark:border-zinc-800 hover:border-zinc-300"
            }`}
          >
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
                Custom Optimization
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-zinc-100 dark:bg-zinc-800 text-zinc-800 dark:text-zinc-300 font-medium">
                Granular
              </span>
            </div>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              Configure exact compression levels, image downsample DPI, and object pruning options.
            </p>
          </button>
        </div>

        {/* Custom Settings Panel */}
        {profile === "custom" && (
          <div className="p-4 rounded-xl bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800 space-y-4 mb-6">
            <div className="flex items-center gap-2 text-xs font-semibold text-zinc-700 dark:text-zinc-300 uppercase tracking-wider">
              <Sliders className="w-4 h-4 text-zinc-500" />
              Custom Optimization Parameters
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  Flate Deflate Level (1–9): {compressionLevel}
                </label>
                <input
                  type="range"
                  min={1}
                  max={9}
                  value={compressionLevel}
                  onChange={(e) => setCompressionLevel(parseInt(e.target.value, 10))}
                  className="w-full h-1.5 bg-zinc-200 dark:bg-zinc-700 rounded-lg appearance-none cursor-pointer"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  Target Image DPI: {targetDpi} DPI
                </label>
                <input
                  type="range"
                  min={72}
                  max={300}
                  step={10}
                  value={targetDpi}
                  onChange={(e) => setTargetDpi(parseInt(e.target.value, 10))}
                  className="w-full h-1.5 bg-zinc-200 dark:bg-zinc-700 rounded-lg appearance-none cursor-pointer"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  JPEG Quality: {imageQuality}%
                </label>
                <input
                  type="range"
                  min={20}
                  max={95}
                  step={5}
                  value={imageQuality}
                  onChange={(e) => setImageQuality(parseInt(e.target.value, 10))}
                  className="w-full h-1.5 bg-zinc-200 dark:bg-zinc-700 rounded-lg appearance-none cursor-pointer"
                />
              </div>

              <div className="space-y-2 pt-2">
                <label className="flex items-center gap-2 text-xs text-zinc-700 dark:text-zinc-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={downsampleImages}
                    onChange={(e) => setDownsampleImages(e.target.checked)}
                    className="rounded text-amber-500 focus:ring-amber-500"
                  />
                  Downsample High-DPI Images
                </label>
                <label className="flex items-center gap-2 text-xs text-zinc-700 dark:text-zinc-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={removeUnusedObjects}
                    onChange={(e) => setRemoveUnusedObjects(e.target.checked)}
                    className="rounded text-amber-500 focus:ring-amber-500"
                  />
                  Purge Unreferenced Orphan Objects
                </label>
                <label className="flex items-center gap-2 text-xs text-zinc-700 dark:text-zinc-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={stripMetadata}
                    onChange={(e) => setStripMetadata(e.target.checked)}
                    className="rounded text-amber-500 focus:ring-amber-500"
                  />
                  Strip Excess Metadata & Thumbnails
                </label>
              </div>
            </div>
          </div>
        )}

        <Button
          type="button"
          onClick={handleCompress}
          disabled={disabled || isProcessing}
          className="w-full sm:w-auto"
        >
          {isProcessing ? "Optimizing PDF..." : "Execute Compression"}
        </Button>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-4 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900 text-xs text-red-800 dark:text-red-300 flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Compression Report Card */}
      {report && (
        <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5 text-emerald-500" />
              <h3 className="font-semibold text-zinc-900 dark:text-zinc-100">
                Compression Analysis Report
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
                <Download className="w-4 h-4 text-emerald-600" />
                Download ({formatBytes(report.optimizedSizeBytes)})
              </Button>
            )}
          </div>

          {/* Metric Comparison Tiles */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-800">
              <span className="text-xs text-zinc-500 block">Original Size</span>
              <span className="text-base font-bold text-zinc-800 dark:text-zinc-200">
                {formatBytes(report.originalSizeBytes)}
              </span>
            </div>
            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-800">
              <span className="text-xs text-zinc-500 block">Optimized Size</span>
              <span className="text-base font-bold text-emerald-600 dark:text-emerald-400">
                {formatBytes(report.optimizedSizeBytes)}
              </span>
            </div>
            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-800">
              <span className="text-xs text-zinc-500 block">Bytes Saved</span>
              <span className="text-base font-bold text-zinc-800 dark:text-zinc-200">
                {formatBytes(report.bytesSaved)}
              </span>
            </div>
            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-800">
              <span className="text-xs text-zinc-500 block">Size Reduction</span>
              <span
                className={`text-base font-bold ${
                  report.percentChange <= 0
                    ? "text-emerald-600 dark:text-emerald-400"
                    : "text-amber-600 dark:text-amber-400"
                }`}
              >
                {report.percentChange <= 0
                  ? `${Math.abs(report.percentChange)}%`
                  : `+${report.percentChange}%`}
              </span>
            </div>
          </div>

          {/* Signature Warning */}
          {report.hasSignatures && report.signatureWarning && (
            <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-xs text-amber-800 dark:text-amber-300 flex items-start gap-2">
              <ShieldAlert className="w-4 h-4 mt-0.5 shrink-0" />
              <span>{report.signatureWarning}</span>
            </div>
          )}

          {/* Operations Applied Checklist */}
          {report.operationsApplied.length > 0 && (
            <div>
              <span className="text-xs font-semibold text-zinc-600 dark:text-zinc-400 block mb-1">
                Optimizations Applied:
              </span>
              <ul className="space-y-1">
                {report.operationsApplied.map((op, i) => (
                  <li key={i} className="text-xs text-zinc-700 dark:text-zinc-300 flex items-center gap-1.5">
                    <Sparkles className="w-3 h-3 text-amber-500 shrink-0" />
                    <span>{op}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Quality Warnings */}
          {report.qualityWarnings.length > 0 && (
            <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 space-y-1">
              {report.qualityWarnings.map((w, i) => (
                <p key={i}>• {w}</p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
