"use client";

import * as React from "react";
import { FileSearch } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/types";
import { errorHelp } from "@/lib/error-help";
import { AccessibilityPanel } from "./accessibility-panel";
import { Alert } from "./alert";
import { DocumentIntelligencePanel } from "./document-intelligence-panel";
import { Problem } from "./job-progress";
import { OptimizationAnalysisPanel } from "./optimization-analysis-panel";
import { SignatureCheckPanel } from "./signature-check-panel";

const PANELS = {
  structure: { label: "Inspect document", Panel: DocumentIntelligencePanel },
  accessibility: { label: "Accessibility", Panel: AccessibilityPanel },
  size: { label: "What uses space", Panel: OptimizationAnalysisPanel },
  signatures: { label: "Check signatures", Panel: SignatureCheckPanel },
};

/** Optional checks of the chosen PDF. They change nothing. */
export function DocumentTools({
  file,
  upload,
}: {
  file: File;
  upload: () => Promise<string>;
}) {
  const [open, setOpen] = React.useState<{ name: keyof typeof PANELS; fileId: string } | null>(null);
  const [isLoading, setIsLoading] = React.useState(false);
  const [problem, setProblem] = React.useState<Problem | null>(null);
  const Panel = open && PANELS[open.name].Panel;

  const toggle = async (name: keyof typeof PANELS) => {
    if (open?.name === name) return setOpen(null);
    setIsLoading(true);
    setProblem(null);
    try {
      setOpen({ name, fileId: await upload() });
    } catch (err) {
      setProblem({
        message: err instanceof Error ? err.message : "The upload failed.",
        code: err instanceof ApiError ? err.code : undefined,
      });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/40 border border-zinc-200 dark:border-zinc-800 text-xs space-y-2">
        <p className="flex items-center gap-2 text-zinc-500">
          <FileSearch className="w-4 h-4 text-brand-600" />
          Optional checks. They upload the file to our server and do not change it.
        </p>
        <div className="flex flex-wrap gap-1.5">
          {(Object.keys(PANELS) as (keyof typeof PANELS)[]).map((name) => (
            <Button
              key={name}
              type="button"
              variant={open?.name === name ? "secondary" : "outline"}
              size="sm"
              aria-pressed={open?.name === name}
              onClick={() => toggle(name)}
              disabled={isLoading}
            >
              {PANELS[name].label}
            </Button>
          ))}
        </div>
      </div>
      {problem && <Alert message={problem.message} help={errorHelp(problem.code)} code={problem.code} />}
      {open && Panel && <Panel fileId={open.fileId} filename={file.name} onClose={() => setOpen(null)} />}
    </div>
  );
}
