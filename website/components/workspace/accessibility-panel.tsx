"use client";

import * as React from "react";
import {
  Accessibility,
  AlertTriangle,
  CheckCircle2,
  Download,
  RefreshCw,
  Sparkles,
  X,
  XCircle,
} from "lucide-react";
import { apiClient } from "@/lib/api/client";
import {
  AccessibilityFinding,
  AccessibilityInspectionResponse,
} from "@/lib/api/types";
import { Button } from "@/components/ui/button";

export interface AccessibilityPanelProps {
  fileId: string;
  filename: string;
  onClose: () => void;
}

export function AccessibilityPanel({
  fileId,
  filename,
  onClose,
}: AccessibilityPanelProps) {
  const [inspection, setInspection] =
    React.useState<AccessibilityInspectionResponse | null>(null);
  const [isLoading, setIsLoading] = React.useState<boolean>(true);
  const [error, setError] = React.useState<string | null>(null);

  // Remediation state
  const [titleInput, setTitleInput] = React.useState<string>("");
  const [langInput, setLangInput] = React.useState<string>("en-US");
  const [isRemediating, setIsRemediating] = React.useState<boolean>(false);
  const [remediatedFileId, setRemediatedFileId] = React.useState<string | null>(null);
  const [remediatedFilename, setRemediatedFilename] = React.useState<string | null>(null);
  const [remediationMsg, setRemediationMsg] = React.useState<string | null>(null);

  const [version, setVersion] = React.useState(0);
  const refresh = () => {
    setIsLoading(true);
    setError(null);
    setVersion((v) => v + 1);
  };

  React.useEffect(() => {
    let active = true;
    apiClient
      .inspectAccessibility(fileId)
      .then((data) => {
        if (!active) return;
        setInspection(data);
        if (data.title) setTitleInput(data.title);
        if (data.language) setLangInput(data.language);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Accessibility audit failed.");
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [fileId, version]);

  const handleRemediate = async () => {
    if (!fileId) return;
    setIsRemediating(true);
    setError(null);
    setRemediationMsg(null);

    try {
      const res = await apiClient.remediateAccessibility(fileId, {
        title: titleInput.trim() || undefined,
        language: langInput.trim() || undefined,
      });
      setRemediatedFileId(res.outputFileId);
      setRemediatedFilename(res.filename);
      setRemediationMsg(`Successfully applied ${res.appliedRemediations.length} remediation(s).`);
      // Refresh inspection
      refresh();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Remediation failed.";
      setError(msg);
    } finally {
      setIsRemediating(false);
    }
  };

  const handleDownloadRemediated = async () => {
    if (!remediatedFileId) return;
    try {
      const dl = await apiClient.downloadFile(remediatedFileId, {
        overrideFilename: remediatedFilename || `${filename.replace(/\.pdf$/i, "")}_accessible.pdf`,
      });
      apiClient.triggerBrowserDownload(dl);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Download failed.");
    }
  };

  const getSeverityIcon = (sev: string) => {
    switch (sev) {
      case "error":
        return <XCircle className="w-4 h-4 text-red-500 shrink-0" />;
      case "warning":
        return <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />;
      case "info":
      default:
        return <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />;
    }
  };

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-md p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b border-zinc-100 dark:border-zinc-800">
        <div className="flex items-center gap-2">
          <Accessibility className="w-5 h-5 text-teal-600 dark:text-teal-400" />
          <div>
            <h3 className="font-semibold text-zinc-900 dark:text-zinc-100 text-sm">
              PDF Accessibility Inspection & Remediation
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
          Auditing logical structure, headings, alt text, language & tags...
        </div>
      )}

      {error && (
        <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900 text-xs text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {inspection && !isLoading && (
        <div className="space-y-6">
          {/* Score & Compliance Badge */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="p-4 rounded-xl bg-teal-50/50 dark:bg-teal-950/20 border border-teal-200 dark:border-teal-900/50 flex flex-col justify-between">
              <span className="text-xs font-semibold text-teal-800 dark:text-teal-300 uppercase tracking-wider">
                Accessibility Score
              </span>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="text-3xl font-extrabold text-teal-700 dark:text-teal-300">
                  {inspection.overallScore}
                </span>
                <span className="text-xs text-teal-600 dark:text-teal-400">/ 100</span>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800 flex flex-col justify-between">
              <span className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
                Compliance Status
              </span>
              <div className="mt-2">
                <span
                  className={`text-xs px-2.5 py-1 rounded-full font-bold uppercase tracking-wider ${
                    inspection.complianceEstimate === "Substantially compliant"
                      ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                      : inspection.complianceEstimate === "Partially compliant"
                      ? "bg-amber-100 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
                      : "bg-red-100 text-red-800 dark:bg-red-950/40 dark:text-red-300"
                  }`}
                >
                  {inspection.complianceEstimate}
                </span>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800 flex flex-col justify-between">
              <span className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
                Structure Overview
              </span>
              <div className="mt-1 text-xs text-zinc-600 dark:text-zinc-400 space-y-0.5">
                <p>• Tagged PDF: {inspection.isTagged ? "Yes" : "No"}</p>
                <p>• Headings: {inspection.headingCount}</p>
                <p>• Images with Alt: {inspection.imagesWithAltText}/{inspection.imageCount}</p>
              </div>
            </div>
          </div>

          {/* Categorized Findings */}
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-500 mb-2">
              Accessibility Findings ({inspection.findings.length})
            </h4>
            <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
              {inspection.findings.map((f: AccessibilityFinding) => (
                <div
                  key={f.id}
                  className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/30 text-xs flex items-start gap-2.5"
                >
                  {getSeverityIcon(f.severity)}
                  <div className="flex-1 space-y-0.5">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                        [{f.category}] {f.message}
                      </span>
                      <span className="text-[10px] uppercase font-bold text-zinc-400">
                        {f.severity}
                      </span>
                    </div>
                    <p className="text-zinc-500 dark:text-zinc-400 text-[11px]">
                      Remediation: {f.remediation}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Guided Remediation Panel */}
          <div className="p-4 rounded-xl bg-teal-50/30 dark:bg-teal-950/10 border border-teal-200 dark:border-teal-900/40 space-y-4">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-teal-800 dark:text-teal-300">
              <Sparkles className="w-4 h-4 text-teal-500" />
              Guided Accessibility Remediation
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  Document Title (Sets /Title & XMP dc:title)
                </label>
                <input
                  type="text"
                  value={titleInput}
                  onChange={(e) => setTitleInput(e.target.value)}
                  placeholder="Enter descriptive document title..."
                  className="w-full text-xs rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-3 py-2 text-zinc-900 dark:text-zinc-100"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  Natural Language (Sets Catalog /Lang)
                </label>
                <input
                  type="text"
                  value={langInput}
                  onChange={(e) => setLangInput(e.target.value)}
                  placeholder="e.g. en-US, es, fr, de..."
                  className="w-full text-xs rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-3 py-2 text-zinc-900 dark:text-zinc-100"
                />
              </div>
            </div>

            <div className="flex items-center gap-3">
              <Button
                type="button"
                onClick={handleRemediate}
                disabled={isRemediating}
                size="sm"
                className="gap-1"
              >
                {isRemediating ? "Remediating..." : "Apply Remediations"}
              </Button>
              {remediatedFileId && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleDownloadRemediated}
                  className="gap-1.5 text-teal-700 dark:text-teal-300"
                >
                  <Download className="w-4 h-4" />
                  Download Remediated PDF
                </Button>
              )}
            </div>

            {remediationMsg && (
              <p className="text-xs text-emerald-600 dark:text-emerald-400 font-medium">
                {remediationMsg}
              </p>
            )}
          </div>

          <p className="text-[11px] text-zinc-400 dark:text-zinc-500 italic">
            Disclaimer: {inspection.disclaimer}
          </p>
        </div>
      )}
    </div>
  );
}
