"use client";

import * as React from "react";
import Link from "next/link";
import { Laptop, Clock, ArrowRight, ShieldCheck, FileSearch, Sparkles } from "lucide-react";
import { getAllTools, getToolById, isConversionTool, EnrichedToolItem } from "@/lib/catalog";
import { apiClient } from "@/lib/api/client";
import { JobResponse } from "@/lib/schemas/job";
import { FormField } from "@/lib/schemas/document";
import { validateToolFile, validateRotationParameters, parsePageRanges } from "@/lib/validation";
import { ToolHeader } from "./tool-header";
import { FileSelector } from "./file-selector";
import { RotateSettings } from "./rotate-settings";
import { PageSelectionSettings } from "./page-selection-settings";
import { SecuritySettings } from "./security-settings";
import { EditPdfWorkspace, EditOperation } from "./edit-pdf-workspace";
import { PdfFormsWorkspace } from "./pdf-forms-workspace";
import { SignPdfWorkspace } from "./sign-pdf-workspace";
import { ComparePdfWorkspace } from "./compare-pdf-workspace";
import { CompressPdfWorkspace } from "./compress-pdf-workspace";
import { PdfToPdfaWorkspace } from "./pdf-to-pdfa-workspace";
import { AccessibilityPanel } from "./accessibility-panel";
import { OptimizationAnalysisPanel } from "./optimization-analysis-panel";
import { DocumentIntelligencePanel } from "./document-intelligence-panel";
import { PreflightReview } from "./preflight-review";
import { JobLifecycleTracker } from "./job-lifecycle-tracker";
import { JobResultCard } from "./job-result-card";
import { Button } from "@/components/ui/button";

export interface WorkspaceViewProps {
  initialToolId?: string;
  allowToolSwitching?: boolean;
}

export function WorkspaceView({
  initialToolId = "rotate-pdf",
  allowToolSwitching = true,
}: WorkspaceViewProps) {
  const allTools = React.useMemo(() => getAllTools(), []);
  const [selectedToolId, setSelectedToolId] = React.useState<string>(initialToolId);
  const selectedTool: EnrichedToolItem = React.useMemo(() => {
    return getToolById(selectedToolId) || getToolById("rotate-pdf")!;
  }, [selectedToolId]);

  // File state
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);

  // Rotate settings
  const [angle, setAngle] = React.useState<number>(90);
  const [pageMode, setPageMode] = React.useState<"all" | "custom">("all");
  const [customPages, setCustomPages] = React.useState<string>("");

  // Security & Phase 10 settings
  const [password, setPassword] = React.useState<string>("");
  const [confirmPassword, setConfirmPassword] = React.useState<string>("");
  const [targetText, setTargetText] = React.useState<string>("");
  const [ocrLanguage, setOcrLanguage] = React.useState<string>("eng");
  const [isRedactionConfirmed, setIsRedactionConfirmed] = React.useState<boolean>(false);

  // Phase 11: Edit PDF settings
  const [editOperations, setEditOperations] = React.useState<EditOperation[]>([]);

  // Phase 11: PDF Forms settings
  const [formFields, setFormFields] = React.useState<FormField[]>([]);
  const [formValues, setFormValues] = React.useState<Record<string, string | boolean>>({});
  const [formFlatten, setFormFlatten] = React.useState<boolean>(false);
  const [isInspectingForms, setIsInspectingForms] = React.useState<boolean>(false);
  const [formHasXfa, setFormHasXfa] = React.useState<boolean>(false);
  const [formWarnings, setFormWarnings] = React.useState<string[]>([]);

  // Phase 11: Document Intelligence Inspection modal state
  const [showIntelligence, setShowIntelligence] = React.useState<boolean>(false);
  const [uploadedFileToken, setUploadedFileToken] = React.useState<string | null>(null);
  const [isUploadingForDoc, setIsUploadingForDoc] = React.useState<boolean>(false);

  // Phase 13: Accessibility and Optimization inspection state
  const [showAccessibility, setShowAccessibility] = React.useState<boolean>(false);
  const [showOptimization, setShowOptimization] = React.useState<boolean>(false);

  // Lifecycle state
  const [isSubmitting, setIsSubmitting] = React.useState<boolean>(false);
  const [activeJob, setActiveJob] = React.useState<JobResponse | null>(null);
  const [isPolling, setIsPolling] = React.useState<boolean>(false);
  const [isCancelling, setIsCancelling] = React.useState<boolean>(false);
  const [generalError, setGeneralError] = React.useState<string | null>(null);

  // Abort controller ref for in-flight polling
  const pollingAbortControllerRef = React.useRef<AbortController | null>(null);

  // Clean up polling controller on unmount
  React.useEffect(() => {
    return () => {
      if (pollingAbortControllerRef.current) {
        pollingAbortControllerRef.current.abort();
      }
    };
  }, []);

  const handleToolChange = (newToolId: string) => {
    if (newToolId === selectedToolId) return;
    if (pollingAbortControllerRef.current) {
      pollingAbortControllerRef.current.abort();
    }
    setSelectedToolId(newToolId);
    setSelectedFile(null);
    setActiveJob(null);
    setIsPolling(false);
    setIsCancelling(false);
    setGeneralError(null);
    setPassword("");
    setConfirmPassword("");
    setTargetText("");
    setIsRedactionConfirmed(false);
    setEditOperations([]);
    setFormFields([]);
    setFormValues({});
    setFormFlatten(false);
    setFormHasXfa(false);
    setFormWarnings([]);
    setShowIntelligence(false);
    setUploadedFileToken(null);
  };

  // Automatic AcroForm detection when file selected in pdf-forms
  React.useEffect(() => {
    let isCancelled = false;
    if (selectedTool.id === "pdf-forms" && selectedFile) {
      const inspectForms = async () => {
        setIsInspectingForms(true);
        setFormWarnings([]);
        try {
          const uploadRes = await apiClient.uploadFile(selectedFile, selectedFile.name);
          if (isCancelled) return;
          setUploadedFileToken(uploadRes.fileId);
          const formRes = await apiClient.inspectForms(uploadRes.fileId);
          if (isCancelled) return;
          setFormFields(formRes.fields);
          setFormHasXfa(formRes.hasXfa);
          setFormWarnings(formRes.warnings);
          const initialVals: Record<string, string | boolean> = {};
          for (const f of formRes.fields) {
            if (f.defaultValue !== null && f.defaultValue !== undefined) {
              initialVals[f.name] = f.defaultValue;
            }
          }
          setFormValues(initialVals);
        } catch {
          // Graceful fallback if inspection fails or unparseable
        } finally {
          if (!isCancelled) setIsInspectingForms(false);
        }
      };
      inspectForms();
    }
    return () => {
      isCancelled = true;
    };
  }, [selectedTool.id, selectedFile]);

  // Automatic upload intake for Phase 12 signature & comparison workspaces
  React.useEffect(() => {
    let isCancelled = false;
    if (
      (selectedTool.id === "sign-pdf" || selectedTool.id === "compare-pdf") &&
      selectedFile &&
      !uploadedFileToken
    ) {
      const uploadInit = async () => {
        try {
          const uploadRes = await apiClient.uploadFile(selectedFile, selectedFile.name);
          if (!isCancelled) {
            setUploadedFileToken(uploadRes.fileId);
          }
        } catch {
          // Handled gracefully in UI
        }
      };
      uploadInit();
    }
    return () => {
      isCancelled = true;
    };
  }, [selectedTool.id, selectedFile, uploadedFileToken]);

  const handleInspectDocument = async () => {
    if (!selectedFile) return;
    if (showIntelligence) {
      setShowIntelligence(false);
      return;
    }
    setIsUploadingForDoc(true);
    setGeneralError(null);
    try {
      let token = uploadedFileToken;
      if (!token) {
        const uploadRes = await apiClient.uploadFile(selectedFile, selectedFile.name);
        token = uploadRes.fileId;
        setUploadedFileToken(token);
      }
      setShowIntelligence(true);
    } catch (err) {
      setGeneralError(err instanceof Error ? err.message : "Failed to upload document for analysis");
    } finally {
      setIsUploadingForDoc(false);
    }
  };

  const handleToggleAccessibility = async () => {
    if (!selectedFile) return;
    if (showAccessibility) {
      setShowAccessibility(false);
      return;
    }
    setIsUploadingForDoc(true);
    setGeneralError(null);
    try {
      let token = uploadedFileToken;
      if (!token) {
        const uploadRes = await apiClient.uploadFile(selectedFile, selectedFile.name);
        token = uploadRes.fileId;
        setUploadedFileToken(token);
      }
      setShowAccessibility(true);
    } catch (err) {
      setGeneralError(err instanceof Error ? err.message : "Failed to upload document for accessibility audit");
    } finally {
      setIsUploadingForDoc(false);
    }
  };

  const handleToggleOptimization = async () => {
    if (!selectedFile) return;
    if (showOptimization) {
      setShowOptimization(false);
      return;
    }
    setIsUploadingForDoc(true);
    setGeneralError(null);
    try {
      let token = uploadedFileToken;
      if (!token) {
        const uploadRes = await apiClient.uploadFile(selectedFile, selectedFile.name);
        token = uploadRes.fileId;
        setUploadedFileToken(token);
      }
      setShowOptimization(true);
    } catch (err) {
      setGeneralError(err instanceof Error ? err.message : "Failed to upload document for optimization analysis");
    } finally {
      setIsUploadingForDoc(false);
    }
  };

  const isOnlineSupported = React.useMemo(() => {
    return selectedTool.isOnlineSupported || isConversionTool(selectedTool.id);
  }, [selectedTool]);

  const isSettingsValid = React.useMemo(() => {
    if (!isOnlineSupported) return false;
    if (selectedTool.id === "rotate-pdf") {
      if (pageMode === "custom") {
        const res = parsePageRanges(customPages);
        return res.valid;
      }
      return true;
    }
    if (selectedTool.id === "remove-pages" || selectedTool.id === "extract-pages") {
      const res = parsePageRanges(customPages);
      return res.valid && Boolean(res.pages && res.pages.length > 0);
    }
    if (selectedTool.id === "organize-pages") {
      return customPages.trim().length > 0;
    }
    if (selectedTool.id === "protect-pdf") {
      return password.length > 0 && password === confirmPassword;
    }
    if (selectedTool.id === "unlock-pdf") {
      return password.length > 0;
    }
    if (selectedTool.id === "redact-pdf") {
      return targetText.trim().length > 0 && isRedactionConfirmed;
    }
    if (selectedTool.id === "repair-pdf" || selectedTool.id === "ocr-pdf") {
      return true;
    }
    if (selectedTool.id === "edit-pdf") {
      return editOperations.length > 0;
    }
    if (selectedTool.id === "pdf-forms" || selectedTool.id === "sign-pdf" || selectedTool.id === "compare-pdf") {
      return true;
    }
    // Conversion tools require no extra parameters and are valid by default
    return true;
  }, [
    selectedTool,
    isOnlineSupported,
    pageMode,
    customPages,
    password,
    confirmPassword,
    targetText,
    isRedactionConfirmed,
    editOperations,
  ]);

  const settingsDescription = React.useMemo(() => {
    if (selectedTool.id === "rotate-pdf") {
      const pageDesc = pageMode === "all" ? "All pages" : `Pages ${customPages || "(unspecified)"}`;
      return `${angle}° clockwise on ${pageDesc}`;
    }
    if (selectedTool.id === "remove-pages") {
      return `Remove pages: ${customPages || "(unspecified)"}`;
    }
    if (selectedTool.id === "extract-pages") {
      return `Extract pages: ${customPages || "(unspecified)"}`;
    }
    if (selectedTool.id === "organize-pages") {
      return `New order: ${customPages || "(unspecified)"}`;
    }
    if (selectedTool.id === "protect-pdf") {
      return "ISO 32000-1 128-bit encryption with password protection";
    }
    if (selectedTool.id === "unlock-pdf") {
      return "Authorized password decryption and /Encrypt removal";
    }
    if (selectedTool.id === "redact-pdf") {
      return `Permanently purge: '${targetText || "(unspecified)"}'`;
    }
    if (selectedTool.id === "repair-pdf") {
      return "Structural XRef and catalog recovery";
    }
    if (selectedTool.id === "ocr-pdf") {
      return `Searchable text layer (${ocrLanguage})`;
    }
    if (selectedTool.id === "edit-pdf") {
      return `${editOperations.length} overlay operation(s) (text, shapes, annotations)`;
    }
    if (selectedTool.id === "pdf-forms") {
      const fieldCount = Object.keys(formValues).length;
      return `${fieldCount} field value(s)${formFlatten ? ", flattened into static content" : " (interactive AcroForm)"}`;
    }
    if (selectedTool.id === "sign-pdf") {
      return "Visual handwritten stamp or ISO 32000-1 cryptographic digital signature";
    }
    if (selectedTool.id === "compare-pdf") {
      return "Dual document structural revision and text comparison";
    }
    const conversionDescriptions: Record<string, string> = {
      "word-to-pdf": "Keep layout, fonts, images, and tables in a PDF",
      "powerpoint-to-pdf": "One PDF page per slide, in the original slide size",
      "excel-to-pdf": "All sheets with charts, columns fitted to the page width",
      "html-to-pdf": "Secure sandbox rendering with SSRF protection",
      "jpg-to-pdf": "Lossless image passthrough with original dimensions",
      "pdf-to-word": "Editable DOCX with headings, lists, tables, and images",
      "pdf-to-excel": "One XLSX sheet per detected table, with real numbers",
      "pdf-to-powerpoint": "One slide per page with editable text",
      "pdf-to-markdown": "Extract structured headings, tables, and lists into CommonMark",
      "pdf-to-pdfa": "Convert to ISO 19005 archival standard (PDF/A-1b)",
    };
    return conversionDescriptions[selectedTool.id] || "Standard processing settings";
  }, [
    selectedTool,
    angle,
    pageMode,
    customPages,
    targetText,
    ocrLanguage,
    editOperations,
    formValues,
    formFlatten,
  ]);

  const isReadyToProcess = Boolean(
    isOnlineSupported && selectedFile && isSettingsValid && !activeJob
  );

  const handleSubmit = async () => {
    if (!selectedFile) {
      setGeneralError("Please select a valid file before proceeding.");
      return;
    }

    const fileCheck = validateToolFile(selectedFile, selectedTool.id);
    if (!fileCheck.valid) {
      setGeneralError(fileCheck.error || "Invalid file");
      return;
    }

    let parameters: Record<string, unknown> = {};

    if (selectedTool.id === "rotate-pdf") {
      let parsedPages: "all" | number[] = "all";
      if (pageMode === "custom") {
        const res = parsePageRanges(customPages);
        if (!res.valid || !res.pages) {
          setGeneralError(res.error || "Invalid custom page ranges");
          return;
        }
        parsedPages = res.pages;
      }

      const paramsCheck = validateRotationParameters({ angle, pages: parsedPages });
      if (!paramsCheck.valid) {
        setGeneralError(paramsCheck.error || "Invalid parameters");
        return;
      }
      parameters = {
        angle: paramsCheck.angle,
        pages: paramsCheck.pages,
      };
    } else if (selectedTool.id === "remove-pages" || selectedTool.id === "extract-pages") {
      const res = parsePageRanges(customPages);
      if (!res.valid || !res.pages) {
        setGeneralError(res.error || "Please enter valid page numbers or ranges.");
        return;
      }
      parameters = {
        pages: customPages.trim(),
      };
    } else if (selectedTool.id === "organize-pages") {
      if (!customPages.trim()) {
        setGeneralError("Please enter the page permutation sequence (e.g. 2, 1, 3).");
        return;
      }
      parameters = {
        order: customPages.trim(),
      };
    } else if (selectedTool.id === "protect-pdf") {
      if (!password) {
        setGeneralError("Please specify a document password.");
        return;
      }
      if (password !== confirmPassword) {
        setGeneralError("Passwords do not match.");
        return;
      }
      parameters = {
        password,
        userPassword: password,
      };
    } else if (selectedTool.id === "unlock-pdf") {
      if (!password) {
        setGeneralError("Please enter the document password to unlock.");
        return;
      }
      parameters = {
        password,
      };
    } else if (selectedTool.id === "redact-pdf") {
      if (!targetText.trim()) {
        setGeneralError("Please specify text to permanently redact.");
        return;
      }
      if (!isRedactionConfirmed) {
        setGeneralError("Please confirm that you understand redaction is permanent.");
        return;
      }
      parameters = {
        targetText: targetText.trim(),
        sanitizeMetadata: true,
      };
    } else if (selectedTool.id === "ocr-pdf") {
      parameters = {
        language: ocrLanguage || "eng",
      };
    } else if (selectedTool.id === "repair-pdf") {
      parameters = {};
    } else if (selectedTool.id === "edit-pdf") {
      if (editOperations.length === 0) {
        setGeneralError("Please add at least one edit operation (text overlay, shape, or annotation).");
        return;
      }
      parameters = {
        operations: editOperations,
      };
    } else if (selectedTool.id === "pdf-forms") {
      parameters = {
        formValues,
        flatten: formFlatten,
      };
    } else if (selectedTool.id === "sign-pdf") {
      parameters = {
        mode: "visual",
        visualSignature: {
          page: 1,
          signerName: "Authorized Signer",
        },
      };
    } else if (selectedTool.id === "compare-pdf") {
      parameters = {
        generatePdf: true,
      };
    }

    setIsSubmitting(true);
    setGeneralError(null);

    try {
      // 1. Upload File
      const uploadRes = await apiClient.uploadFile(selectedFile, selectedFile.name);

      // 2. Submit Job
      const jobRes = await apiClient.createJob({
        toolId: selectedTool.id,
        parameters,
        files: [
          {
            fileId: uploadRes.fileId,
            filename: uploadRes.filename,
            sizeBytes: uploadRes.sizeBytes,
            contentType: uploadRes.contentType,
          },
        ],
      });

      setActiveJob(jobRes);
      setIsSubmitting(false);

      // 3. Begin Polling
      setIsPolling(true);
      const abortCtrl = new AbortController();
      pollingAbortControllerRef.current = abortCtrl;

      const finalJob = await apiClient.pollJobStatus(jobRes.jobId, {
        signal: abortCtrl.signal,
        intervalMs: 1200,
        backoffMultiplier: 1.15,
        maxIntervalMs: 3000,
        onProgress: (updated) => {
          setActiveJob(updated);
        },
      });

      setActiveJob(finalJob);
    } catch (err: unknown) {
      if (err instanceof Error && err.name === "AbortError") {
        return;
      }
      const msg = err instanceof Error ? err.message : "Job submission failed";
      setGeneralError(msg);
    } finally {
      setIsSubmitting(false);
      setIsPolling(false);
      pollingAbortControllerRef.current = null;
    }
  };

  const handleCancel = async () => {
    if (!activeJob) return;
    setIsCancelling(true);

    try {
      if (pollingAbortControllerRef.current) {
        pollingAbortControllerRef.current.abort();
      }
      const cancelledJob = await apiClient.cancelJob(activeJob.jobId);
      setActiveJob(cancelledJob);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to cancel job.";
      setGeneralError(msg);
    } finally {
      setIsCancelling(false);
      setIsPolling(false);
    }
  };

  const handleReset = () => {
    if (pollingAbortControllerRef.current) {
      pollingAbortControllerRef.current.abort();
    }
    setSelectedFile(null);
    setActiveJob(null);
    setIsPolling(false);
    setIsCancelling(false);
    setGeneralError(null);
    setPageMode("all");
    setCustomPages("");
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      {/* Tool Header */}
      <ToolHeader tool={selectedTool} showBackLink={true} />

      {/* Tool Selector Bar (if tool switching is allowed) */}
      {allowToolSwitching && (
        <div className="mb-8 p-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <label
              htmlFor="workspace-tool-picker"
              className="text-xs font-semibold text-zinc-500 uppercase tracking-wider block mb-1"
            >
              Active Tool
            </label>
            <p className="text-xs text-zinc-600 dark:text-zinc-400">
              Select one of the 33 canonical tools to view its capability and configuration.
            </p>
          </div>

          <select
            id="workspace-tool-picker"
            value={selectedToolId}
            onChange={(e) => handleToolChange(e.target.value)}
            disabled={isSubmitting || Boolean(activeJob && !activeJob.completedAt)}
            className="w-full sm:w-64 rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-brand-500"
          >
            <optgroup label="Verified Online Engine (Page Tools)">
              {allTools
                .filter((t) => t.isOnlineSupported)
                .map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} (Online Ready)
                  </option>
                ))}
            </optgroup>
            <optgroup label="Verified Online Engine (Conversions)">
              {allTools
                .filter((t) => isConversionTool(t.id))
                .map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} (Online Ready)
                  </option>
                ))}
            </optgroup>
            <optgroup label="Mobile Offline Available">
              {allTools
                .filter(
                  (t) =>
                    t.isMobileSupported &&
                    !t.isOnlineSupported &&
                    !isConversionTool(t.id)
                )
                .map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} (Mobile App)
                  </option>
                ))}
            </optgroup>
            <optgroup label="Planned Tools">
              {allTools
                .filter(
                  (t) =>
                    !t.isMobileSupported &&
                    !t.isOnlineSupported &&
                    !isConversionTool(t.id)
                )
                .map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} (Planned)
                  </option>
                ))}
            </optgroup>
          </select>
        </div>
      )}

      {/* Workspace Body */}
      {isOnlineSupported ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Left 2 Columns: File Input, Configuration & Results */}
          <div className="lg:col-span-2 space-y-6">
            {!activeJob?.result ? (
              <>
                <FileSelector
                  selectedFile={selectedFile}
                  onFileSelect={setSelectedFile}
                  disabled={isSubmitting || Boolean(activeJob)}
                  toolId={selectedTool.id}
                />

                {selectedFile?.name.toLowerCase().endsWith(".pdf") && (
                  <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800 text-xs">
                    <div className="flex items-center gap-2">
                      <FileSearch className="w-4 h-4 text-brand-600" />
                      <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                        Document Tools
                      </span>
                      <span className="text-zinc-400 hidden sm:inline">
                        — Structure, accessibility audit & optimization analysis
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={handleInspectDocument}
                        disabled={isUploadingForDoc || isSubmitting}
                        className="text-xs h-7 gap-1"
                      >
                        <Sparkles className="w-3 h-3 text-brand-500" />
                        {isUploadingForDoc
                          ? "Loading..."
                          : showIntelligence
                          ? "Hide Conformance"
                          : "Inspect Conformance"}
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={handleToggleAccessibility}
                        disabled={isUploadingForDoc || isSubmitting}
                        className="text-xs h-7 gap-1"
                      >
                        {showAccessibility ? "Hide Accessibility" : "Accessibility Audit"}
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={handleToggleOptimization}
                        disabled={isUploadingForDoc || isSubmitting}
                        className="text-xs h-7 gap-1"
                      >
                        {showOptimization ? "Hide Breakdown" : "Optimization Breakdown"}
                      </Button>
                    </div>
                  </div>
                )}

                {showIntelligence && uploadedFileToken && selectedFile && (
                  <DocumentIntelligencePanel
                    fileId={uploadedFileToken}
                    filename={selectedFile.name}
                    onClose={() => setShowIntelligence(false)}
                  />
                )}

                {showAccessibility && uploadedFileToken && selectedFile && (
                  <AccessibilityPanel
                    fileId={uploadedFileToken}
                    filename={selectedFile.name}
                    onClose={() => setShowAccessibility(false)}
                  />
                )}

                {showOptimization && uploadedFileToken && selectedFile && (
                  <OptimizationAnalysisPanel
                    fileId={uploadedFileToken}
                    filename={selectedFile.name}
                    onClose={() => setShowOptimization(false)}
                  />
                )}

                {selectedTool.id === "rotate-pdf" ? (
                  <RotateSettings
                    angle={angle}
                    onAngleChange={setAngle}
                    pageMode={pageMode}
                    onPageModeChange={setPageMode}
                    customPages={customPages}
                    onCustomPagesChange={setCustomPages}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : selectedTool.id === "remove-pages" ||
                  selectedTool.id === "extract-pages" ||
                  selectedTool.id === "organize-pages" ? (
                  <PageSelectionSettings
                    toolId={selectedTool.id}
                    value={customPages}
                    onChange={setCustomPages}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : [
                    "protect-pdf",
                    "unlock-pdf",
                    "redact-pdf",
                    "repair-pdf",
                    "ocr-pdf",
                  ].includes(selectedTool.id) ? (
                  <SecuritySettings
                    toolId={selectedTool.id}
                    password={password}
                    onPasswordChange={setPassword}
                    confirmPassword={confirmPassword}
                    onConfirmPasswordChange={setConfirmPassword}
                    targetText={targetText}
                    onTargetTextChange={setTargetText}
                    language={ocrLanguage}
                    onLanguageChange={setOcrLanguage}
                    isConfirmed={isRedactionConfirmed}
                    onConfirmedChange={setIsRedactionConfirmed}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : selectedTool.id === "edit-pdf" ? (
                  <EditPdfWorkspace
                    operations={editOperations}
                    onChange={setEditOperations}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : selectedTool.id === "pdf-forms" ? (
                  <PdfFormsWorkspace
                    fields={formFields}
                    formValues={formValues}
                    onFormValuesChange={setFormValues}
                    flatten={formFlatten}
                    onFlattenChange={setFormFlatten}
                    isInspecting={isInspectingForms}
                    hasXfa={formHasXfa}
                    warnings={formWarnings}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : selectedTool.id === "sign-pdf" ? (
                  <SignPdfWorkspace
                    fileId={uploadedFileToken || ""}
                    filename={selectedFile?.name || "document.pdf"}
                    pageCount={1}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : selectedTool.id === "compare-pdf" ? (
                  <ComparePdfWorkspace
                    primaryFileId={uploadedFileToken || ""}
                    primaryFilename={selectedFile?.name || "original.pdf"}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : selectedTool.id === "compress-pdf" ? (
                  <CompressPdfWorkspace
                    fileId={uploadedFileToken || ""}
                    filename={selectedFile?.name || "document.pdf"}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : selectedTool.id === "pdf-to-pdfa" ? (
                  <PdfToPdfaWorkspace
                    fileId={uploadedFileToken || ""}
                    filename={selectedFile?.name || "document.pdf"}
                    disabled={isSubmitting || Boolean(activeJob)}
                  />
                ) : null}

                <PreflightReview
                  toolName={selectedTool.name}
                  selectedFile={selectedFile}
                  settingsDescription={settingsDescription}
                  isReady={isReadyToProcess}
                  isSubmitting={isSubmitting}
                  errorMessage={generalError}
                  onSubmit={handleSubmit}
                />
              </>
            ) : (
              <JobResultCard job={activeJob} onReset={handleReset} />
            )}
          </div>

          {/* Right Column: Processing Status and Privacy Guarantee */}
          <div className="space-y-6">
            <JobLifecycleTracker
              job={activeJob}
              isPolling={isPolling}
              onCancel={handleCancel}
              onRetry={handleReset}
              isCancelling={isCancelling}
            />

            <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-900/50 p-5 text-xs text-zinc-600 dark:text-zinc-400 space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-zinc-900 dark:text-zinc-100 flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                Confidentiality Assurance
              </h4>
              <p className="leading-relaxed">
                Documents submitted via this workspace are sent directly to the Startup-PDF processing
                API and processed there, with every Office conversion isolated in its own process.
              </p>
              <ul className="space-y-1.5 list-disc pl-4 text-zinc-500">
                <li>No analytics or OCR data capture on document content</li>
                <li>Intermediate memory purged immediately after processing</li>
                <li>Outputs deleted automatically after 60 minutes</li>
                <li>For 100% offline local processing, use our mobile application</li>
              </ul>
            </div>
          </div>
        </div>
      ) : (
        /* Notice for Offline-Only or Planned Tools */
        <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-8 shadow-sm text-center max-w-2xl mx-auto space-y-6">
          <div className="inline-flex p-3 rounded-full bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300">
            {selectedTool.isMobileSupported ? (
              <Laptop className="w-8 h-8 text-blue-600" />
            ) : (
              <Clock className="w-8 h-8 text-amber-600" />
            )}
          </div>

          <div>
            <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">
              {selectedTool.displayName || selectedTool.name}
            </h2>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400 leading-relaxed">
              {selectedTool.isMobileSupported
                ? "This tool is fully implemented and verified for 100% offline local execution on your mobile device. Online server processing is currently under evaluation."
                : "This tool specification is officially cataloged in our canonical product contract. Processing engine integration is planned on the technical roadmap."}
            </p>
          </div>

          <div className="p-4 rounded-lg bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200/60 dark:border-zinc-700/60 text-xs text-left space-y-2">
            <div className="flex justify-between">
              <span className="font-medium text-zinc-500">Execution Status:</span>
              <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                {selectedTool.capabilityBadgeText}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="font-medium text-zinc-500">Supported Formats:</span>
              <span className="text-zinc-700 dark:text-zinc-300">
                {selectedTool.inputTypes.join(", ")} &rarr; {selectedTool.outputTypes.join(", ")}
              </span>
            </div>
            {selectedTool.candidateEngines && (
              <div className="flex justify-between">
                <span className="font-medium text-zinc-500">Evaluated Engines:</span>
                <span className="text-zinc-700 dark:text-zinc-300">
                  {selectedTool.candidateEngines.join(", ")}
                </span>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            {selectedTool.isMobileSupported ? (
              <Link href="/download">
                <Button className="flex items-center gap-2">
                  <Laptop className="w-4 h-4" />
                  <span>Get Offline Mobile App</span>
                </Button>
              </Link>
            ) : null}

            <Button
              variant="outline"
              onClick={() => handleToolChange("rotate-pdf")}
              className="flex items-center gap-2"
            >
              <span>Try Online Rotate PDF</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
