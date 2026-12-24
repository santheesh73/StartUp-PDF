"use client";

import * as React from "react";
import Link from "next/link";
import { Clock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/types";
import { EnrichedToolItem, getAllTools, getToolById } from "@/lib/catalog";
import { FileUploadResponse, JobResponse } from "@/lib/schemas/job";
import {
  describeSettings,
  initialValues,
  settingsError,
  toolOptions,
  toParameters,
} from "@/lib/tool-options";
import { acceptedExtensions } from "@/lib/validation";
import { DocumentTools } from "./document-tools";
import { EditOperation, EditPdfWorkspace } from "./edit-pdf-workspace";
import { FileSelector } from "./file-selector";
import { JobProblem, JobProgress, Problem, Progress, endedProblem } from "./job-progress";
import { JobResultCard } from "./job-result-card";
import { FormValues, PdfFormsWorkspace } from "./pdf-forms-workspace";
import { PreflightReview } from "./preflight-review";
import { ToolHeader } from "./tool-header";
import { ToolSettings } from "./tool-settings";

export interface WorkspaceViewProps {
  initialToolId?: string;
  allowToolSwitching?: boolean;
}

export function WorkspaceView({
  initialToolId = "rotate-pdf",
  allowToolSwitching = true,
}: WorkspaceViewProps) {
  const [toolId, setToolId] = React.useState(initialToolId);
  const tool = getToolById(toolId) ?? getToolById("rotate-pdf")!;

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      <ToolHeader tool={tool} showBackLink={true} />
      {allowToolSwitching && <ToolPicker toolId={tool.id} onChange={setToolId} />}
      {/* The key discards files, settings and passwords when another tool is chosen */}
      {tool.isOnlineSupported ? <ToolFlow key={tool.id} tool={tool} /> : <NotAvailable tool={tool} />}
    </div>
  );
}

function ToolPicker({ toolId, onChange }: { toolId: string; onChange: (toolId: string) => void }) {
  const groups = [
    { label: "Available online", tools: getAllTools().filter((t) => t.isOnlineSupported) },
    { label: "Not available online", tools: getAllTools().filter((t) => !t.isOnlineSupported) },
  ];
  return (
    <div className="mb-8 p-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <label htmlFor="workspace-tool-picker" className="text-sm font-semibold">
        Tool
      </label>
      <select
        id="workspace-tool-picker"
        value={toolId}
        onChange={(event) => onChange(event.target.value)}
        className="w-full sm:w-72 rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100"
      >
        {groups.map((group) => (
          <optgroup key={group.label} label={group.label}>
            {group.tools.map((tool) => (
              <option key={tool.id} value={tool.id}>
                {tool.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </div>
  );
}

function NotAvailable({ tool }: { tool: EnrichedToolItem }) {
  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-8 text-center space-y-4">
      <Clock className="w-8 h-8 mx-auto text-amber-600" />
      <h2 className="text-lg font-bold">{tool.name} is not available online yet</h2>
      <p className="text-sm text-zinc-600 dark:text-zinc-400">
        A tool appears here after it has passed our tests on real files.
      </p>
      <Link href="/tools" className="inline-block">
        <Button variant="outline">See all tools</Button>
      </Link>
    </div>
  );
}

/** Choose files, set options, review, process, download. Every tool uses these steps. */
function ToolFlow({ tool }: { tool: EnrichedToolItem }) {
  const options = toolOptions(tool.id);
  const [files, setFiles] = React.useState<File[]>([]);
  const [values, setValues] = React.useState(() => initialValues(options));
  const [operations, setOperations] = React.useState<EditOperation[]>([]);
  const [formValues, setFormValues] = React.useState<FormValues>({});
  const [flatten, setFlatten] = React.useState(false);

  const [progress, setProgress] = React.useState<Progress | null>(null);
  const [problem, setProblem] = React.useState<Problem | null>(null);
  const [finished, setFinished] = React.useState<JobResponse | null>(null);

  const running = React.useRef<{ abort: AbortController; jobId?: string } | null>(null);
  const uploads = React.useRef(new Map<File, FileUploadResponse>());

  React.useEffect(() => () => running.current?.abort.abort(), []);

  const changeFiles = (chosen: File[]) => {
    setFiles(chosen);
    setProblem(null);
    if (options.editor === "forms") setFormValues({});
  };

  /** Upload a file once. A later step uses the same upload, until it is about to expire. */
  const upload = async (
    file: File,
    signal?: AbortSignal,
    onProgress?: (fraction: number) => void
  ): Promise<FileUploadResponse> => {
    const known = uploads.current.get(file);
    if (known && Date.parse(known.expiresAt) - Date.now() > 5 * 60_000) return known;
    const stored = await apiClient.uploadFile(file, file.name, { signal, onProgress });
    uploads.current.set(file, stored);
    return stored;
  };

  const { minFiles = 1 } = options;
  const missing =
    files.length < minFiles
      ? minFiles > 1
        ? `Choose at least ${minFiles} files.`
        : "Choose a file."
      : options.editor === "edit"
        ? operations.length
          ? null
          : "Add at least one change."
        : options.editor === "forms"
          ? Object.keys(formValues).length || flatten
            ? null
            : "Fill in at least one field."
          : settingsError(options, values);

  const parameters = () =>
    options.editor === "edit"
      ? { operations }
      : options.editor === "forms"
        ? { formValues, flatten }
        : toParameters(options, values);

  const settings =
    options.editor === "edit"
      ? [{ label: "Changes", value: String(operations.length) }]
      : options.editor === "forms"
        ? [
            { label: "Fields filled in", value: String(Object.keys(formValues).length) },
            { label: "Form can still be changed", value: flatten ? "No" : "Yes" },
          ]
        : describeSettings(options, values);

  const start = async () => {
    const abort = new AbortController();
    const run: { abort: AbortController; jobId?: string } = { abort };
    running.current = run;
    setProblem(null);
    try {
      const stored: FileUploadResponse[] = [];
      for (const [index, file] of files.entries()) {
        const report = (fraction: number) =>
          setProgress({ step: "uploading", file: index + 1, files: files.length, fraction });
        report(0);
        stored.push(await upload(file, abort.signal, report));
      }
      setProgress({ step: "queued" });
      const created = await apiClient.createJob(
        {
          toolId: tool.id,
          parameters: parameters(),
          files: stored.map(({ fileId, filename, sizeBytes, contentType }) => ({
            fileId,
            filename,
            sizeBytes,
            contentType,
          })),
        },
        { signal: abort.signal, idempotencyKey: crypto.randomUUID() }
      );
      run.jobId = created.jobId;
      const job = await apiClient.pollJobStatus(created.jobId, {
        signal: abort.signal,
        intervalMs: 700,
        maxIntervalMs: 3000,
        maxAttempts: Infinity, // The server ends every job that takes too long
        onProgress: ({ status }) => {
          if (status === "queued" || status === "processing") setProgress({ step: status });
        },
      });
      if (job.result) setFinished(job);
      else setProblem(endedProblem(job.status, job.error));
    } catch (err) {
      if (abort.signal.aborted) return;
      if (err instanceof ApiError && ["INVALID_FILE_REFERENCE", "FILE_EXPIRED"].includes(err.code)) {
        uploads.current.clear();
      }
      setProblem(
        err instanceof ApiError
          ? { message: err.message, code: err.code, correlationId: err.correlationId }
          : { message: "Something went wrong on this page. Reload it and try again." }
      );
    } finally {
      if (running.current === run) {
        running.current = null;
        setProgress(null);
      }
    }
  };

  const cancel = async () => {
    const run = running.current;
    if (!run) return;
    running.current = null;
    run.abort.abort();
    setProgress(null);
    try {
      if (run.jobId) await apiClient.cancelJob(run.jobId);
      setProblem(endedProblem("cancelled"));
    } catch {
      setProblem({
        message: "We could not tell the server to stop the job. It ends by itself, and its result is deleted.",
      });
    }
  };

  const reset = () => {
    setFinished(null);
    setFiles([]);
    setValues(initialValues(options));
    setOperations([]);
    setFormValues({});
    setFlatten(false);
  };

  const [first] = files;
  const fileKey = first ? `${first.name}-${first.size}-${first.lastModified}` : "none";
  const isSinglePdf = files.length === 1 && acceptedExtensions(tool.id)[0] === ".pdf";
  const uploadFirst = async () => (await upload(first)).fileId;

  // The first three steps stay in the page, so that nothing is lost when the user tries again
  const isSetup = !finished && !progress && !problem;

  return (
    <>
      {finished?.result ? (
        <JobResultCard jobId={finished.jobId} toolId={tool.id} result={finished.result} onReset={reset} />
      ) : progress ? (
        <JobProgress progress={progress} onCancel={cancel} />
      ) : problem ? (
        <JobProblem problem={problem} onRetry={() => setProblem(null)} />
      ) : null}
      <div className="space-y-6" hidden={!isSetup}>
        <FileSelector toolId={tool.id} options={options} files={files} onChange={changeFiles} />
        {isSinglePdf && <DocumentTools key={`tools-${fileKey}`} file={first} upload={uploadFirst} />}
        {options.editor === "edit" ? (
          <EditPdfWorkspace operations={operations} onChange={setOperations} />
        ) : options.editor === "forms" ? (
          <PdfFormsWorkspace
            key={`form-${fileKey}`}
            file={first ?? null}
            upload={uploadFirst}
            values={formValues}
            onValuesChange={setFormValues}
            flatten={flatten}
            onFlattenChange={setFlatten}
          />
        ) : (
          <ToolSettings options={options} values={values} onChange={setValues} />
        )}
        <PreflightReview
          toolName={tool.name}
          files={files}
          settings={settings}
          limitations={tool.limitations}
          missing={missing}
            onSubmit={start}
        />
      </div>
    </>
  );
}
