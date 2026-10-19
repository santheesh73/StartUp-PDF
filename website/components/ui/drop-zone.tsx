import * as React from "react";
import { cn } from "@/lib/utilities/cn";
import { UploadCloud, File, AlertCircle, X } from "lucide-react";

export interface DropZoneProps {
  accept?: string;
  maxSizeBytes?: number;
  maxFiles?: number;
  multiple?: boolean;
  disabled?: boolean;
  onFilesSelected?: (files: File[]) => void;
  onError?: (errorMessage: string) => void;
  className?: string;
}

export function DropZone({
  accept = ".pdf,application/pdf",
  maxSizeBytes = 50 * 1024 * 1024, // 50MB default
  maxFiles = 10,
  multiple = false,
  disabled = false,
  onFilesSelected,
  onError,
  className,
}: DropZoneProps) {
  const [isDragOver, setIsDragOver] = React.useState(false);
  const [selectedFiles, setSelectedFiles] = React.useState<File[]>([]);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const acceptedExtensions = React.useMemo(() => {
    return accept
      .split(",")
      .map((ext) => ext.trim().toLowerCase())
      .filter(Boolean);
  }, [accept]);

  const validateFiles = (files: File[]): File[] => {
    setErrorMsg(null);
    if (!files.length) return [];

    if (!multiple && files.length > 1) {
      const msg = "Please select only one document.";
      setErrorMsg(msg);
      onError?.(msg);
      return [files[0]];
    }

    if (multiple && files.length > maxFiles) {
      const msg = `Maximum allowed files is ${maxFiles}.`;
      setErrorMsg(msg);
      onError?.(msg);
      return files.slice(0, maxFiles);
    }

    const valid: File[] = [];
    for (const f of files) {
      // Size check
      if (f.size > maxSizeBytes) {
        const mb = Math.round(maxSizeBytes / (1024 * 1024));
        const msg = `File "${f.name}" exceeds maximum allowed size of ${mb}MB.`;
        setErrorMsg(msg);
        onError?.(msg);
        continue;
      }

      // Extension / MIME check
      const ext = `.${f.name.split(".").pop()?.toLowerCase()}`;
      const mime = f.type.toLowerCase();
      const matches =
        acceptedExtensions.length === 0 ||
        acceptedExtensions.some(
          (rule) => rule === ext || rule === mime || (rule.endsWith("/*") && mime.startsWith(rule.replace("/*", "")))
        );

      if (!matches) {
        const msg = `File "${f.name}" format is not supported. Accepted formats: ${accept}`;
        setErrorMsg(msg);
        onError?.(msg);
        continue;
      }

      valid.push(f);
    }

    return valid;
  };

  const handleFiles = (incoming: FileList | null) => {
    if (!incoming || disabled) return;
    const array = Array.from(incoming);
    const valid = validateFiles(array);
    if (valid.length) {
      const updated = multiple ? [...selectedFiles, ...valid] : valid;
      setSelectedFiles(updated);
      onFilesSelected?.(updated);
    }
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
    handleFiles(e.dataTransfer.files);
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

  const removeFile = (index: number, e: React.MouseEvent) => {
    e.stopPropagation();
    const updated = selectedFiles.filter((_, i) => i !== index);
    setSelectedFiles(updated);
    onFilesSelected?.(updated);
  };

  return (
    <div className={cn("w-full flex flex-col space-y-3", className)}>
      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-label="Upload document drop zone. Drag and drop PDF files here, or click to browse."
        onClick={handleClick}
        onKeyDown={handleKeyDown}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={cn(
          "relative flex flex-col items-center justify-center p-8 text-center rounded-xl border-2 border-dashed transition-all cursor-pointer select-none",
          "bg-zinc-50 dark:bg-zinc-900/50 border-zinc-300 dark:border-zinc-700 hover:border-zinc-400 dark:hover:border-zinc-600",
          {
            "border-brand-600 bg-red-50/40 dark:bg-red-950/20 scale-[1.01]": isDragOver,
            "opacity-50 cursor-not-allowed": disabled,
            "border-red-400 dark:border-red-600": !!errorMsg,
          }
        )}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept={accept}
          multiple={multiple}
          disabled={disabled}
          onChange={(e) => handleFiles(e.target.files)}
          className="hidden"
          aria-hidden="true"
        />

        <div className="p-3 mb-3 rounded-full bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300">
          <UploadCloud className="w-8 h-8 text-brand-600 dark:text-brand-500" />
        </div>

        <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          <span className="text-brand-600 hover:underline">Click to upload</span> or drag and drop
        </p>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          PDF documents up to {Math.round(maxSizeBytes / (1024 * 1024))}MB
        </p>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="flex items-center gap-2 p-3 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg dark:bg-red-950/30 dark:text-red-400 dark:border-red-900/50"
        >
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {selectedFiles.length > 0 && (
        <ul className="flex flex-col space-y-2 mt-2" aria-label="Selected files list">
          {selectedFiles.map((file, idx) => (
            <li
              key={`${file.name}-${idx}`}
              className="flex items-center justify-between p-3 rounded-lg border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900 text-sm"
            >
              <div className="flex items-center space-x-3 truncate">
                <File className="w-4 h-4 text-brand-600 flex-shrink-0" />
                <span className="font-medium text-zinc-800 dark:text-zinc-200 truncate">
                  {file.name}
                </span>
                <span className="text-xs text-zinc-400">
                  ({(file.size / 1024).toFixed(1)} KB)
                </span>
              </div>
              <button
                type="button"
                aria-label={`Remove file ${file.name}`}
                onClick={(e) => removeFile(idx, e)}
                className="p-1 rounded text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-200"
              >
                <X className="w-4 h-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
