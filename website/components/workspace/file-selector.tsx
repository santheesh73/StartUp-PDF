import * as React from "react";
import { UploadCloud, File, AlertCircle, X, CheckCircle2 } from "lucide-react";
import { cn } from "@/lib/utilities/cn";
import { validateToolFile, MAX_UPLOAD_SIZE_BYTES } from "@/lib/validation";

export interface FileSelectorProps {
  selectedFile: File | null;
  onFileSelect: (file: File | null) => void;
  disabled?: boolean;
  toolId?: string;
}

export function FileSelector({
  selectedFile,
  onFileSelect,
  disabled = false,
  toolId = "rotate-pdf",
}: FileSelectorProps) {
  const [isDragOver, setIsDragOver] = React.useState(false);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const handleIncomingFile = (file: File | null) => {
    if (!file) {
      setErrorMessage(null);
      onFileSelect(null);
      return;
    }

    const validation = validateToolFile(file, toolId, {
      maxSizeBytes: MAX_UPLOAD_SIZE_BYTES,
    });

    if (!validation.valid) {
      setErrorMessage(validation.error || "Invalid file");
      onFileSelect(null);
      return;
    }

    setErrorMessage(null);
    onFileSelect(file);
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] || null;
    handleIncomingFile(file);
    // Reset file input value so re-selecting the same file fires change
    e.target.value = "";
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    if (!disabled) setIsDragOver(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    if (disabled) return;
    const file = e.dataTransfer.files?.[0] || null;
    handleIncomingFile(file);
  };

  const handleClick = () => {
    if (!disabled) {
      fileInputRef.current?.click();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if ((e.key === "Enter" || e.key === " ") && !disabled) {
      e.preventDefault();
      fileInputRef.current?.click();
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <label
          id="file-selector-label"
          className="text-sm font-semibold text-zinc-900 dark:text-zinc-100"
        >
          1. Select Input Document
        </label>
        <span className="text-xs text-zinc-500">
          Max server limit: {Math.round(MAX_UPLOAD_SIZE_BYTES / (1024 * 1024))}MB
        </span>
      </div>

      {!selectedFile ? (
        <div
          role="button"
          tabIndex={disabled ? -1 : 0}
          aria-labelledby="file-selector-label"
          aria-describedby="file-selector-hint"
          onClick={handleClick}
          onKeyDown={handleKeyDown}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={cn(
            "relative flex flex-col items-center justify-center p-8 text-center rounded-xl border-2 border-dashed transition-all cursor-pointer select-none",
            "bg-zinc-50 dark:bg-zinc-900/50 border-zinc-300 dark:border-zinc-700 hover:border-brand-500 dark:hover:border-brand-500",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2",
            {
              "border-brand-600 bg-brand-50/40 dark:bg-brand-950/20 scale-[1.01]": isDragOver,
              "opacity-50 cursor-not-allowed": disabled,
              "border-red-400 dark:border-red-600 bg-red-50/20": !!errorMessage,
            }
          )}
        >
          {(() => {
            const toolAccept: Record<string, string> = {
              "jpg-to-pdf": ".jpg,.jpeg,.png,.webp,.bmp,image/*",
              "word-to-pdf": ".docx,.doc,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/msword",
              "powerpoint-to-pdf": ".pptx,.ppt,application/vnd.openxmlformats-officedocument.presentationml.presentation,application/vnd.ms-powerpoint",
              "excel-to-pdf": ".xlsx,.xls,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel",
              "html-to-pdf": ".html,.htm,text/html",
            };
            const acceptStr = toolAccept[toolId] || ".pdf,application/pdf";
            const hintStr = toolAccept[toolId]
              ? `Supported formats: ${toolAccept[toolId].split(",").slice(0, 3).join(", ")}`
              : "Standard ISO 32000-1 .pdf documents only";

            return (
              <>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept={acceptStr}
                  disabled={disabled}
                  onChange={handleInputChange}
                  className="hidden"
                  aria-hidden="true"
                />

                <div className="p-3 mb-3 rounded-full bg-zinc-100 dark:bg-zinc-800 text-brand-600 dark:text-brand-400">
                  <UploadCloud className="w-8 h-8" />
                </div>

                <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
                  <span className="text-brand-600 hover:underline">Click to browse</span> or drag and drop file
                </p>
                <p id="file-selector-hint" className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                  {hintStr}
                </p>
              </>
            );
          })()}
        </div>
      ) : (
        <div className="p-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-sm flex items-center justify-between">
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 flex-shrink-0">
              <CheckCircle2 className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <File className="w-4 h-4 text-zinc-400 flex-shrink-0" />
                <span className="text-sm font-semibold text-zinc-900 dark:text-zinc-100 truncate">
                  {selectedFile.name}
                </span>
              </div>
              <p className="text-xs text-zinc-500 mt-0.5">
                {formatFileSize(selectedFile.size)} &bull; Ready for upload
              </p>
            </div>
          </div>

          <button
            type="button"
            disabled={disabled}
            onClick={() => handleIncomingFile(null)}
            aria-label="Remove selected document"
            className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="flex items-start gap-2.5 p-3 rounded-lg text-xs bg-red-50 text-red-700 dark:bg-red-950/30 dark:text-red-400 border border-red-200 dark:border-red-900"
        >
          <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <span>{errorMessage}</span>
        </div>
      )}
    </div>
  );
}
