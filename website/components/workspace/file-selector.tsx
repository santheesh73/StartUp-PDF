"use client";

import * as React from "react";
import { UploadCloud, File as FileIcon, X, ArrowUp, ArrowDown } from "lucide-react";
import { cn } from "@/lib/utilities/cn";
import { ToolOptions } from "@/lib/tool-options";
import { acceptedExtensions, MAX_UPLOAD_SIZE_BYTES, validateToolFile } from "@/lib/validation";
import { Alert } from "./alert";
import { formatFileSize } from "./format";

export interface FileSelectorProps {
  toolId: string;
  options: ToolOptions;
  files: File[];
  onChange: (files: File[]) => void;
  disabled?: boolean;
}

const iconButton =
  "p-1.5 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors disabled:opacity-40 disabled:pointer-events-none";

export function FileSelector({ toolId, options, files, onChange, disabled = false }: FileSelectorProps) {
  const [isDragOver, setIsDragOver] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const inputRef = React.useRef<HTMLInputElement>(null);
  const { minFiles = 1, maxFiles = 1, fileLabels } = options;
  const extensions = acceptedExtensions(toolId);
  const isFull = files.length >= maxFiles;

  const add = (incoming: File[]) => {
    for (const file of incoming) {
      const check = validateToolFile(file, toolId);
      if (!check.valid) {
        setError(check.error ?? "This file cannot be used.");
        return;
      }
    }
    if (files.length + incoming.length > maxFiles) {
      setError(maxFiles === 1 ? "Choose one file." : `Choose at most ${maxFiles} files.`);
      return;
    }
    setError(null);
    onChange([...files, ...incoming]);
  };

  const move = (from: number, to: number) => {
    const moved = [...files];
    moved.splice(to, 0, ...moved.splice(from, 1));
    onChange(moved);
  };

  const several = maxFiles > 1;
  const order = several && !fileLabels ? " They are used in the order shown." : "";
  const amount =
    minFiles === maxFiles
      ? several
        ? `Choose ${maxFiles} files.`
        : ""
      : `Choose ${minFiles} to ${maxFiles} files.${order}`;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 id="file-selector-label" className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          1. Choose {several ? "files" : "a file"}
        </h2>
        <span className="text-xs text-zinc-500">
          Up to {MAX_UPLOAD_SIZE_BYTES / (1024 * 1024)} MB{several ? " per file" : ""}
        </span>
      </div>

      <input
        ref={inputRef}
        type="file"
        accept={extensions.join(",")}
        multiple={several}
        disabled={disabled}
        aria-labelledby="file-selector-label"
        className="hidden"
        onChange={(event) => {
          add(Array.from(event.target.files ?? []));
          event.target.value = ""; // Choosing the same file again must work
        }}
      />

      {files.map((file, index) => (
        <div
          key={`${index}-${file.name}`}
          data-testid="chosen-file"
          className="p-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-sm flex items-center justify-between"
        >
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 flex-shrink-0">
              <FileIcon className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100 truncate">
                {file.name}
              </p>
              <p className="text-xs text-zinc-500 mt-0.5">
                {fileLabels ? `${fileLabels[index]} • ` : ""}
                {formatFileSize(file.size)}
              </p>
            </div>
          </div>
          <div className="flex items-center">
            {several && (
              <>
                <button
                  type="button"
                  className={iconButton}
                  disabled={disabled || index === 0}
                  onClick={() => move(index, index - 1)}
                  aria-label={`Move ${file.name} up`}
                >
                  <ArrowUp className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  className={iconButton}
                  disabled={disabled || index === files.length - 1}
                  onClick={() => move(index, index + 1)}
                  aria-label={`Move ${file.name} down`}
                >
                  <ArrowDown className="w-4 h-4" />
                </button>
              </>
            )}
            <button
              type="button"
              className={iconButton}
              disabled={disabled}
              onClick={() => onChange(files.filter((_, i) => i !== index))}
              aria-label={`Remove ${file.name}`}
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>
      ))}

      {!isFull && (
        <button
          type="button"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            setIsDragOver(true);
          }}
          onDragLeave={() => setIsDragOver(false)}
          onDrop={(event) => {
            event.preventDefault();
            setIsDragOver(false);
            add(Array.from(event.dataTransfer.files));
          }}
          className={cn(
            "w-full flex flex-col items-center justify-center text-center rounded-xl border-2 border-dashed transition-all",
            "bg-zinc-50 dark:bg-zinc-900/50 border-zinc-300 dark:border-zinc-700 hover:border-brand-500 dark:hover:border-brand-500",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2 disabled:opacity-50",
            files.length ? "p-4" : "p-8",
            { "border-brand-600 bg-brand-50/40 dark:bg-brand-950/20": isDragOver }
          )}
        >
          <span className="p-3 mb-3 rounded-full bg-zinc-100 dark:bg-zinc-800 text-brand-600 dark:text-brand-400">
            <UploadCloud className={files.length ? "w-5 h-5" : "w-8 h-8"} />
          </span>
          <span className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
            <span className="text-brand-600">{files.length ? "Add another file" : "Browse"}</span> or
            drop it here
          </span>
          <span className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            {extensions.map((e) => e.slice(1).toUpperCase()).join(", ")}. {amount}
          </span>
        </button>
      )}

      {error && <Alert message={error} />}
    </div>
  );
}
