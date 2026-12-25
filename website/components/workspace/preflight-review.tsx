import { Info, Play, UploadCloud } from "lucide-react";
import { Button } from "@/components/ui/button";

export interface PreflightReviewProps {
  toolName: string;
  files: File[];
  settings: { label: string; value: string }[];
  limitations: string[];
  /** Why the tool cannot start yet. */
  missing: string | null;
  onSubmit: () => void;
}

export function PreflightReview({
  toolName,
  files,
  settings,
  limitations,
  missing,
  onSubmit,
}: PreflightReviewProps) {
  const rows = [
    { label: files.length > 1 ? "Files" : "File", value: files.map((f) => f.name).join(", ") || "None chosen" },
    ...settings,
  ];

  return (
    <section
      aria-labelledby="review-title"
      className="space-y-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50/60 dark:bg-zinc-900/40 p-5"
    >
      <h2 id="review-title" className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
        3. Review and start
      </h2>

      <dl className="text-xs">
        {rows.map((row) => (
          <div
            key={row.label}
            className="flex justify-between gap-4 py-1.5 border-b border-zinc-200/60 dark:border-zinc-800"
          >
            <dt className="font-medium text-zinc-500">{row.label}</dt>
            <dd className="font-semibold text-zinc-800 dark:text-zinc-200 text-right break-words flex-shrink-0 max-w-[60%]">
              {row.value}
            </dd>
          </div>
        ))}
      </dl>

      {limitations.length > 0 && (
        <div className="flex items-start gap-2 p-3 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-xs text-amber-900 dark:text-amber-200">
          <Info className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <ul className="space-y-1" aria-label="Limitations">
            {limitations.map((limitation) => (
              <li key={limitation}>{limitation}</li>
            ))}
          </ul>
        </div>
      )}

      <p className="flex items-start gap-2 text-xs text-zinc-500 leading-relaxed">
        <UploadCloud className="w-4 h-4 flex-shrink-0 mt-0.5" />
        <span>
          Starting uploads your {files.length > 1 ? "files" : "file"} to our server. Uploads and results are deleted
          automatically about 60 minutes after they were stored. Your original stays unchanged.
        </span>
      </p>

      <Button
        type="button"
        disabled={missing !== null}
        onClick={onSubmit}
        aria-describedby={missing ? "review-missing" : undefined}
        className="w-full h-11 gap-2 font-semibold"
      >
        <Play className="w-4 h-4 fill-current" />
        Start {toolName}
      </Button>
      {missing && (
        <p id="review-missing" className="text-xs text-zinc-500">
          {missing}
        </p>
      )}
    </section>
  );
}
