"use client";

import * as React from "react";
import {
  ShieldCheck,
  ShieldAlert,
  Lock,
  Unlock,
  FileCode2,
  FileSpreadsheet,
  Link2,
  FileCheck2,
  AlertTriangle,
  Info,
  Terminal,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { DocumentSecurityInspectionResponse } from "@/lib/schemas/security";

export interface SecurityInspectionPanelProps {
  fileId: string;
  filename: string;
  onClose?: () => void;
}

export function SecurityInspectionPanel({
  fileId,
  filename,
  onClose,
}: SecurityInspectionPanelProps) {
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [report, setReport] = React.useState<DocumentSecurityInspectionResponse | null>(null);

  React.useEffect(() => {
    let isMounted = true;
    const fetchInspection = async () => {
      try {
        setLoading(true);
        setError(null);
        const data = await apiClient.inspectDocumentSecurity(fileId);
        if (isMounted) setReport(data);
      } catch (err) {
        if (isMounted) {
          setError(err instanceof Error ? err.message : "Failed to load security inspection.");
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    };
    fetchInspection();
    return () => {
      isMounted = false;
    };
  }, [fileId]);

  if (loading) {
    return (
      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-4 animate-pulse">
        <div className="h-4 bg-zinc-200 dark:bg-zinc-800 rounded w-1/3"></div>
        <div className="h-16 bg-zinc-100 dark:bg-zinc-800/40 rounded-xl"></div>
        <div className="h-24 bg-zinc-100 dark:bg-zinc-800/40 rounded-xl"></div>
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="rounded-xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 p-6 text-xs text-rose-800 dark:text-rose-300 space-y-2">
        <div className="flex items-center gap-2 font-semibold">
          <AlertTriangle className="w-4 h-4 text-rose-600" />
          <span>Security Inspection Failed</span>
        </div>
        <p>{error || "Unable to inspect document security parameters."}</p>
      </div>
    );
  }

  const { isEncrypted, encryptionAlgorithm, permissions, activeContent, totalSignatures, riskIndicators, isSafeVerdict } = report;

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-6">
      {/* Header and Verdict Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-zinc-100 dark:border-zinc-800">
        <div className="flex items-center gap-2.5">
          <div
            className={`p-2 rounded-lg ${
              isSafeVerdict
                ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400"
                : "bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400"
            }`}
          >
            {isSafeVerdict ? <ShieldCheck className="w-5 h-5" /> : <ShieldAlert className="w-5 h-5" />}
          </div>
          <div>
            <h3 className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
              Document Security & Permissions Audit
            </h3>
            <p className="text-xs text-zinc-500 dark:text-zinc-400">{filename}</p>
          </div>
        </div>

        <span
          className={`text-xs px-3 py-1 rounded-full font-semibold ${
            isSafeVerdict
              ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 border border-emerald-300 dark:border-emerald-800"
              : "bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300 border border-amber-300 dark:border-amber-800"
          }`}
        >
          {isSafeVerdict ? "Clean Structural Profile" : "Active Elements Present"}
        </span>
      </div>

      {/* Encryption & Cryptography Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/30 flex items-center justify-between">
          <div className="flex items-center gap-2">
            {isEncrypted ? <Lock className="w-4 h-4 text-brand-600" /> : <Unlock className="w-4 h-4 text-zinc-500" />}
            <span className="font-medium text-zinc-700 dark:text-zinc-300">Encryption</span>
          </div>
          <span className="font-semibold text-zinc-900 dark:text-zinc-100">
            {isEncrypted ? (encryptionAlgorithm ?? "Standard PDF Security") : "Unencrypted"}
          </span>
        </div>

        <div className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/30 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileCheck2 className="w-4 h-4 text-emerald-600" />
            <span className="font-medium text-zinc-700 dark:text-zinc-300">Digital Signatures</span>
          </div>
          <span className="font-semibold text-zinc-900 dark:text-zinc-100">
            {totalSignatures} signature{totalSignatures === 1 ? "" : "s"}
          </span>
        </div>
      </div>

      {/* ISO 32000-1 /P User Access Permissions Mask */}
      <div className="space-y-2">
        <label className="text-xs font-semibold text-zinc-800 dark:text-zinc-200">
          Decoded /P Permissions Matrix
        </label>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
          {[
            { label: "Printing", allowed: permissions.canPrint },
            { label: "High Quality Print", allowed: permissions.canPrintHighQuality },
            { label: "Content Modification", allowed: permissions.canModify },
            { label: "Text/Image Copying", allowed: permissions.canCopy },
            { label: "Annotation & Comments", allowed: permissions.canAnnotate },
            { label: "Form Filling", allowed: permissions.canFillForms },
            { label: "Accessibility Extract", allowed: permissions.canExtractAccessibility },
            { label: "Page Assembly", allowed: permissions.canAssemble },
          ].map((item, idx) => (
            <div
              key={idx}
              className={`p-2 rounded-lg border flex items-center justify-between ${
                item.allowed
                  ? "bg-emerald-50/40 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-900/60 text-emerald-900 dark:text-emerald-300"
                  : "bg-zinc-50 dark:bg-zinc-800/30 border-zinc-200 dark:border-zinc-700 text-zinc-500"
              }`}
            >
              <span className="text-[11px] font-medium truncate">{item.label}</span>
              <span className="text-[10px] font-bold">{item.allowed ? "ALLOWED" : "DENIED"}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Active & Executable Content Discovery */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <label className="text-xs font-semibold text-zinc-800 dark:text-zinc-200">
            Active Content Discovery
          </label>
          <span className="text-[11px] text-zinc-400">Inspected structurally (never executed)</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
          <div
            className={`p-2.5 rounded-lg border ${
              activeContent.hasJavascript
                ? "bg-amber-50 dark:bg-amber-950/30 border-amber-300 dark:border-amber-800 text-amber-900 dark:text-amber-200"
                : "bg-zinc-50 dark:bg-zinc-800/20 border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400"
            }`}
          >
            <div className="flex items-center gap-1.5 font-medium mb-1">
              <FileCode2 className="w-3.5 h-3.5" />
              <span>JavaScript</span>
            </div>
            <p className="text-[11px]">
              {activeContent.hasJavascript
                ? `${activeContent.javascriptActionCount} stream reference(s)`
                : "None detected"}
            </p>
          </div>

          <div
            className={`p-2.5 rounded-lg border ${
              activeContent.hasLaunchActions
                ? "bg-rose-50 dark:bg-rose-950/30 border-rose-300 dark:border-rose-800 text-rose-900 dark:text-rose-200"
                : "bg-zinc-50 dark:bg-zinc-800/20 border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400"
            }`}
          >
            <div className="flex items-center gap-1.5 font-medium mb-1">
              <Terminal className="w-3.5 h-3.5" />
              <span>/Launch Actions</span>
            </div>
            <p className="text-[11px]">
              {activeContent.hasLaunchActions
                ? `${activeContent.launchActionCount} external launcher(s)`
                : "None detected"}
            </p>
          </div>

          <div
            className={`p-2.5 rounded-lg border ${
              activeContent.hasEmbeddedFiles
                ? "bg-blue-50 dark:bg-blue-950/30 border-blue-300 dark:border-blue-800 text-blue-900 dark:text-blue-200"
                : "bg-zinc-50 dark:bg-zinc-800/20 border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400"
            }`}
          >
            <div className="flex items-center gap-1.5 font-medium mb-1">
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>Embedded Files</span>
            </div>
            <p className="text-[11px]">
              {activeContent.hasEmbeddedFiles
                ? `${activeContent.embeddedFileCount} attachment(s)`
                : "None detected"}
            </p>
          </div>

          <div
            className={`p-2.5 rounded-lg border ${
              activeContent.hasExternalUris
                ? "bg-purple-50 dark:bg-purple-950/30 border-purple-300 dark:border-purple-800 text-purple-900 dark:text-purple-200"
                : "bg-zinc-50 dark:bg-zinc-800/20 border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400"
            }`}
          >
            <div className="flex items-center gap-1.5 font-medium mb-1">
              <Link2 className="w-3.5 h-3.5" />
              <span>External URIs</span>
            </div>
            <p className="text-[11px]">
              {activeContent.hasExternalUris
                ? `${activeContent.externalUriCount} web hyperlink(s)`
                : "None detected"}
            </p>
          </div>
        </div>
      </div>

      {/* Risk Indicators List */}
      <div className="space-y-2">
        <label className="text-xs font-semibold text-zinc-800 dark:text-zinc-200">
          Risk & Security Advisory Findings
        </label>
        <div className="space-y-2">
          {riskIndicators.map((risk, idx) => {
            const severityStyle =
              risk.severity === "high"
                ? "bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-900/60 text-rose-900 dark:text-rose-200"
                : risk.severity === "medium"
                ? "bg-amber-50 dark:bg-amber-950/30 border-amber-200 dark:border-amber-900/60 text-amber-900 dark:text-amber-200"
                : "bg-zinc-50 dark:bg-zinc-800/30 border-zinc-200 dark:border-zinc-700 text-zinc-700 dark:text-zinc-300";

            return (
              <div key={idx} className={`p-3 rounded-lg border text-xs space-y-1 ${severityStyle}`}>
                <div className="flex items-center gap-2 font-semibold">
                  {risk.severity === "high" ? (
                    <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                  ) : risk.severity === "medium" ? (
                    <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                  ) : (
                    <Info className="w-4 h-4 text-zinc-500 shrink-0" />
                  )}
                  <span>{risk.title}</span>
                </div>
                <p className="text-[11px] text-zinc-600 dark:text-zinc-400 leading-relaxed pl-6">
                  {risk.description}
                </p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Dismiss / Close */}
      {onClose && (
        <div className="flex justify-end pt-2">
          <Button variant="outline" size="sm" onClick={onClose} className="text-xs">
            Close Security Audit
          </Button>
        </div>
      )}
    </div>
  );
}
