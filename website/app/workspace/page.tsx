"use client";

import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { JobRequestSchema } from "@/lib/schemas/job";

interface UploadedFile {
  id: string;
  name: string;
  size: number;
}

export default function WorkspacePage() {
  const [selectedTool, setSelectedTool] = useState("merge-pdf");
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submissionStatus, setSubmissionStatus] = useState<string | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files) return;
    const newFiles: UploadedFile[] = Array.from(e.target.files).map((f) => ({
      id: crypto.randomUUID(),
      name: f.name,
      size: f.size,
    }));
    setFiles((prev) => [...prev, ...newFiles]);
    setValidationError(null);
  };

  const removeFile = (id: string) => {
    setFiles((prev) => prev.filter((f) => f.id !== id));
  };

  const handleExecute = () => {
    // Validate request schema before dispatching
    const payload = {
      toolId: selectedTool,
      parameters: {},
      files: files.map((f) => ({
        fileId: f.id,
        filename: f.name,
        sizeBytes: f.size,
        contentType: "application/pdf",
      })),
    };

    const result = JobRequestSchema.safeParse(payload);
    if (!result.success) {
      setValidationError(result.error.errors[0]?.message || "Invalid job configuration");
      return;
    }

    setValidationError(null);
    setSubmissionStatus(
      "Phase 1 Foundation: Request validated against OpenAPI contract. " +
      "Active backend connection is optional in Phase 1; backend engine evaluation is documented in docs/engineering/pdf-engine-decision.md."
    );
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
      <div className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight">Online PDF Workspace</h1>
        <p className="mt-2 text-zinc-600 dark:text-zinc-400">
          Upload documents, select operations, and configure processing parameters.
          All client submissions are strictly validated against versioned contracts.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Configuration & File Upload */}
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>1. Select PDF Operation</CardTitle>
              <CardDescription>Choose one of the 33 planned tools to configure</CardDescription>
            </CardHeader>
            <div className="p-6 pt-0">
              <label htmlFor="tool-select" className="sr-only">Choose a PDF tool</label>
              <select
                id="tool-select"
                value={selectedTool}
                onChange={(e) => setSelectedTool(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <optgroup label="Organize">
                  <option value="merge-pdf">Merge PDF</option>
                  <option value="split-pdf">Split PDF</option>
                  <option value="remove-pages">Remove Pages</option>
                  <option value="extract-pages">Extract Pages</option>
                </optgroup>
                <optgroup label="Optimize">
                  <option value="compress-pdf">Compress PDF</option>
                  <option value="repair-pdf">Repair PDF</option>
                  <option value="ocr-pdf">OCR PDF</option>
                </optgroup>
                <optgroup label="Security">
                  <option value="unlock-pdf">Unlock PDF</option>
                  <option value="protect-pdf">Protect PDF</option>
                  <option value="sign-pdf">Sign PDF</option>
                  <option value="redact-pdf">Redact PDF</option>
                </optgroup>
              </select>
            </div>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>2. Input Documents</CardTitle>
              <CardDescription>Select documents from your device to process</CardDescription>
            </CardHeader>
            <div className="p-6 pt-0 space-y-4">
              <div className="border-2 border-dashed border-zinc-300 dark:border-zinc-700 rounded-xl p-8 text-center hover:border-brand-500 transition-colors">
                <input
                  type="file"
                  id="file-upload"
                  multiple
                  accept=".pdf"
                  onChange={handleFileChange}
                  className="hidden"
                />
                <label
                  htmlFor="file-upload"
                  className="cursor-pointer flex flex-col items-center justify-center gap-2"
                >
                  <span className="text-sm font-medium text-brand-600 hover:text-brand-700">
                    Click to select PDF files
                  </span>
                  <span className="text-xs text-zinc-500">Maximum file size: 50MB</span>
                </label>
              </div>

              {files.length > 0 && (
                <ul className="divide-y divide-zinc-200 dark:divide-zinc-800 rounded-lg border border-zinc-200 dark:border-zinc-800">
                  {files.map((file) => (
                    <li
                      key={file.id}
                      className="flex items-center justify-between p-3 text-sm"
                    >
                      <span className="truncate max-w-xs">{file.name}</span>
                      <div className="flex items-center gap-4">
                        <span className="text-xs text-zinc-400">
                          {(file.size / 1024).toFixed(1)} KB
                        </span>
                        <button
                          type="button"
                          onClick={() => removeFile(file.id)}
                          className="text-xs text-red-500 hover:underline"
                        >
                          Remove
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}

              {validationError && (
                <div className="p-3 text-xs text-red-600 bg-red-50 rounded-lg dark:bg-red-950/40 dark:text-red-400 border border-red-200 dark:border-red-900">
                  {validationError}
                </div>
              )}

              <Button
                onClick={handleExecute}
                disabled={files.length === 0}
                className="w-full"
              >
                Execute Operation (Contract Validation)
              </Button>
            </div>
          </Card>
        </div>

        {/* Right Column: Processing Status and Engine Info */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Job Status</CardTitle>
              <CardDescription>Execution tracking and verification state</CardDescription>
            </CardHeader>
            <div className="p-6 pt-0">
              {submissionStatus ? (
                <div className="p-4 rounded-lg bg-zinc-100 dark:bg-zinc-800/60 text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed">
                  {submissionStatus}
                </div>
              ) : (
                <p className="text-xs text-zinc-500">
                  Select input documents and click Execute to validate payload schemas.
                </p>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Privacy Guarantee</CardTitle>
            </CardHeader>
            <div className="p-6 pt-0 text-xs text-zinc-600 dark:text-zinc-400 space-y-2 leading-relaxed">
              <p>&bull; No telemetry or analytics tracking on uploaded documents.</p>
              <p>&bull; Temporary files are purged according to automated lifecycle rules.</p>
              <p>&bull; For 100% offline local processing, use the Startup-PDF mobile app.</p>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
