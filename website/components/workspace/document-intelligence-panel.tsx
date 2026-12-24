"use client";

import * as React from "react";
import {
  FileSearch,
  CheckCircle2,
  XCircle,
  Save,
  Download,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiClient } from "@/lib/api/client";
import {
  DocumentInspectionResponse,
  DocumentValidationResponse,
  MetadataUpdateResponse,
} from "@/lib/schemas/document";

export interface DocumentIntelligencePanelProps {
  fileId: string;
  filename: string;
  onClose?: () => void;
}

export function DocumentIntelligencePanel({
  fileId,
  filename,
  onClose,
}: DocumentIntelligencePanelProps) {
  const [activeTab, setActiveTab] = React.useState<"inspection" | "pages" | "validation" | "metadata">("inspection");

  // Inspection state
  const [inspection, setInspection] = React.useState<DocumentInspectionResponse | null>(null);
  const [isInspecting, setIsInspecting] = React.useState(false);
  const [inspectionError, setInspectionError] = React.useState<string | null>(null);

  // Validation state
  const [validation, setValidation] = React.useState<DocumentValidationResponse | null>(null);
  const [isValidating, setIsValidating] = React.useState(false);
  const [validationError, setValidationError] = React.useState<string | null>(null);

  // Metadata editing state
  const [title, setTitle] = React.useState("");
  const [author, setAuthor] = React.useState("");
  const [subject, setSubject] = React.useState("");
  const [keywords, setKeywords] = React.useState("");
  const [isSavingMetadata, setIsSavingMetadata] = React.useState(false);
  const [metadataSuccess, setMetadataSuccess] = React.useState<MetadataUpdateResponse | null>(null);
  const [metadataError, setMetadataError] = React.useState<string | null>(null);

  // Auto-fetch inspection on mount
  React.useEffect(() => {
    let isMounted = true;
    const fetchInspection = async () => {
      setIsInspecting(true);
      setInspectionError(null);
      try {
        const res = await apiClient.inspectDocument(fileId);
        if (isMounted) {
          setInspection(res);
          // Pre-populate metadata fields
          setTitle(res.metadata.title || "");
          setAuthor(res.metadata.author || "");
          setSubject(res.metadata.subject || "");
          setKeywords(res.metadata.keywords || "");
        }
      } catch (err) {
        if (isMounted) {
          setInspectionError(err instanceof Error ? err.message : "Failed to inspect document");
        }
      } finally {
        if (isMounted) setIsInspecting(false);
      }
    };

    fetchInspection();
    return () => {
      isMounted = false;
    };
  }, [fileId]);

  const handleValidate = async () => {
    setIsValidating(true);
    setValidationError(null);
    try {
      const res = await apiClient.validateDocument(fileId);
      setValidation(res);
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : "Validation check failed");
    } finally {
      setIsValidating(false);
    }
  };

  const handleSaveMetadata = async () => {
    setIsSavingMetadata(true);
    setMetadataError(null);
    setMetadataSuccess(null);
    try {
      const res = await apiClient.updateMetadata({
        fileId,
        title: title.trim() || undefined,
        author: author.trim() || undefined,
        subject: subject.trim() || undefined,
        keywords: keywords.trim() || undefined,
      });
      setMetadataSuccess(res);
    } catch (err) {
      setMetadataError(err instanceof Error ? err.message : "Failed to update metadata");
    } finally {
      setIsSavingMetadata(false);
    }
  };

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-6 shadow-sm">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-zinc-100 dark:border-zinc-800">
        <div className="flex items-center gap-2">
          <FileSearch className="w-5 h-5 text-brand-600" />
          <div>
            <h3 className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
              Document Intelligence & Structural Conformance
            </h3>
            <p className="text-xs text-zinc-500 font-mono">{filename}</p>
          </div>
        </div>
        {onClose && (
          <Button type="button" variant="ghost" size="sm" onClick={onClose} className="text-xs">
            Close
          </Button>
        )}
      </div>

      {/* Tabs */}
      <div className="flex border-b border-zinc-200 dark:border-zinc-800 text-xs">
        <button
          type="button"
          onClick={() => setActiveTab("inspection")}
          className={`py-2 px-3 border-b-2 font-medium transition-colors ${
            activeTab === "inspection"
              ? "border-brand-600 text-brand-600 dark:text-brand-400"
              : "border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
          }`}
        >
          Structure & Metadata
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("pages")}
          className={`py-2 px-3 border-b-2 font-medium transition-colors ${
            activeTab === "pages"
              ? "border-brand-600 text-brand-600 dark:text-brand-400"
              : "border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
          }`}
        >
          Page Analysis ({inspection?.pages.length ?? 0})
        </button>
        <button
          type="button"
          onClick={() => {
            setActiveTab("validation");
            if (!validation && !isValidating) handleValidate();
          }}
          className={`py-2 px-3 border-b-2 font-medium transition-colors ${
            activeTab === "validation"
              ? "border-brand-600 text-brand-600 dark:text-brand-400"
              : "border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
          }`}
        >
          Validation Suite
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("metadata")}
          className={`py-2 px-3 border-b-2 font-medium transition-colors ${
            activeTab === "metadata"
              ? "border-brand-600 text-brand-600 dark:text-brand-400"
              : "border-transparent text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
          }`}
        >
          Edit Metadata
        </button>
      </div>

      {/* Tab 1: Structure & Inspection */}
      {activeTab === "inspection" && (
        <div className="space-y-4">
          {isInspecting ? (
            <div className="py-8 text-center text-xs text-zinc-500">
              <div className="animate-spin w-5 h-5 border-2 border-brand-600 border-t-transparent rounded-full mx-auto mb-2" />
              Parsing ISO 32000-1 document structure...
            </div>
          ) : inspectionError ? (
            <div className="p-3 rounded-lg bg-red-50 text-red-600 text-xs">{inspectionError}</div>
          ) : inspection ? (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-400 block text-[11px]">PDF Version</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200 font-mono">
                  {inspection.pdfVersion}
                </span>
              </div>
              <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-400 block text-[11px]">Page Count</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {inspection.pageCount} pages
                </span>
              </div>
              <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-400 block text-[11px]">File Size</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200 font-mono">
                  {(inspection.fileSizeBytes / 1024).toFixed(1)} KB
                </span>
              </div>
              <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-400 block text-[11px]">Encryption</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {inspection.isEncrypted ? "Protected (/Encrypt)" : "None"}
                </span>
              </div>
              <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-400 block text-[11px]">Embedded Fonts</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {inspection.embeddedFonts.length} fonts
                </span>
              </div>
              <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-400 block text-[11px]">Embedded Images</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {inspection.embeddedImageCount} images
                </span>
              </div>
              <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-400 block text-[11px]">AcroForms / Fields</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {inspection.hasAcroForm ? `${inspection.formFieldCount} fields` : "None"}
                </span>
              </div>
              <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                <span className="text-zinc-400 block text-[11px]">OCR Status</span>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  {inspection.needsOcr ? "Required (Scanned)" : "Native Text Available"}
                </span>
              </div>
            </div>
          ) : null}
        </div>
      )}

      {/* Tab 2: Page-by-Page Content Analysis */}
      {activeTab === "pages" && inspection && (
        <div className="space-y-2 max-h-[340px] overflow-y-auto pr-1">
          {inspection.pages.map((p) => (
            <div
              key={p.pageNumber}
              className="p-3 rounded-lg border border-zinc-200/80 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/30 text-xs space-y-1.5"
            >
              <div className="flex items-center justify-between font-semibold text-zinc-900 dark:text-zinc-100">
                <span>Page {p.pageNumber}</span>
                <span className="font-mono text-zinc-400 text-[11px]">
                  {p.width.toFixed(0)} x {p.height.toFixed(0)} pt ({p.rotation}°)
                </span>
              </div>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px] text-zinc-600 dark:text-zinc-400">
                <span>Extractable Text: {p.hasExtractableText ? "Yes" : "None"}</span>
                <span>Est. Characters: ~{p.estimatedTextCharacters}</span>
                <span>Images: {p.imageCount}</span>
                <span>Scanned: {p.appearsScanned ? "Yes (Image Page)" : "No"}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Tab 3: Validation Suite */}
      {activeTab === "validation" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-xs text-zinc-500">
              Structural ISO 32000-1 Verification Checklist
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleValidate}
              disabled={isValidating}
              className="text-xs h-7"
            >
              {isValidating ? "Validating..." : "Re-run Validation"}
            </Button>
          </div>

          {isValidating ? (
            <div className="py-6 text-center text-xs text-zinc-500">
              <div className="animate-spin w-5 h-5 border-2 border-brand-600 border-t-transparent rounded-full mx-auto mb-2" />
              Running structural integrity checks...
            </div>
          ) : validationError ? (
            <div className="p-3 rounded-lg bg-red-50 text-red-600 text-xs">{validationError}</div>
          ) : validation ? (
            <div className="space-y-2">
              <div
                className={`flex items-center gap-2 p-3 rounded-lg border text-xs font-semibold ${
                  validation.isValid
                    ? "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/30 dark:text-emerald-300 dark:border-emerald-900"
                    : "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/30 dark:text-red-300 dark:border-red-900"
                }`}
              >
                {validation.isValid ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                ) : (
                  <XCircle className="w-4 h-4 text-red-600 shrink-0" />
                )}
                <span>
                  {validation.isValid
                    ? "Document Passed Structural Conformance Checks"
                    : "Document Integrity Issues Detected"}
                </span>
              </div>

              <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1">
                {validation.checks.map((c) => (
                  <div
                    key={c.name}
                    className="flex items-start gap-2.5 p-2 rounded-md bg-zinc-50 dark:bg-zinc-800/40 text-xs"
                  >
                    {c.passed ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <span className="font-semibold text-zinc-800 dark:text-zinc-200 capitalize">
                        {c.name.replace(/_/g, " ")}:
                      </span>{" "}
                      <span className="text-zinc-600 dark:text-zinc-400">{c.message}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      )}

      {/* Tab 4: Metadata Editor */}
      {activeTab === "metadata" && (
        <div className="space-y-4">
          <p className="text-xs text-zinc-500">
            Edit ISO 32000-1 standard metadata in the `/Info` dictionary. Preserves unedited keys and updates ModDate non-destructively.
          </p>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div className="space-y-1">
              <Label className="text-xs">Document Title</Label>
              <Input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Q3 Financial Statement"
                disabled={isSavingMetadata}
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Author</Label>
              <Input
                value={author}
                onChange={(e) => setAuthor(e.target.value)}
                placeholder="e.g. Jane Doe"
                disabled={isSavingMetadata}
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Subject</Label>
              <Input
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g. Quarterly Accounting Report"
                disabled={isSavingMetadata}
              />
            </div>
            <div className="space-y-1">
              <Label className="text-xs">Keywords</Label>
              <Input
                value={keywords}
                onChange={(e) => setKeywords(e.target.value)}
                placeholder="e.g. finance, quarterly, audit"
                disabled={isSavingMetadata}
              />
            </div>
          </div>

          {metadataError && (
            <div className="p-3 rounded-lg bg-red-50 text-red-600 text-xs">{metadataError}</div>
          )}

          {metadataSuccess && (
            <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900/60 text-xs text-emerald-800 dark:text-emerald-300 flex items-center justify-between">
              <span>Metadata updated successfully!</span>
              <a
                href={metadataSuccess.downloadUrl}
                download={metadataSuccess.filename}
                className="inline-flex items-center gap-1 font-semibold underline"
              >
                <Download className="w-3.5 h-3.5" /> Download Updated PDF
              </a>
            </div>
          )}

          <Button
            type="button"
            variant="primary"
            size="sm"
            onClick={handleSaveMetadata}
            disabled={isSavingMetadata}
            className="gap-1.5"
          >
            <Save className="w-3.5 h-3.5" />
            {isSavingMetadata ? "Updating..." : "Save Metadata"}
          </Button>
        </div>
      )}
    </div>
  );
}
