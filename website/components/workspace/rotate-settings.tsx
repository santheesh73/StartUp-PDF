import * as React from "react";
import { RotateCw, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utilities/cn";
import { parsePageRanges } from "@/lib/validation";

export interface RotateSettingsProps {
  angle: number;
  onAngleChange: (angle: number) => void;
  pageMode: "all" | "custom";
  onPageModeChange: (mode: "all" | "custom") => void;
  customPages: string;
  onCustomPagesChange: (pages: string) => void;
  disabled?: boolean;
}

export function RotateSettings({
  angle,
  onAngleChange,
  pageMode,
  onPageModeChange,
  customPages,
  onCustomPagesChange,
  disabled = false,
}: RotateSettingsProps) {
  const angleOptions = [
    { value: 90, label: "90° Clockwise", desc: "Turn right once" },
    { value: 180, label: "180° Invert", desc: "Turn upside down" },
    { value: 270, label: "270° Counter-Clockwise", desc: "Turn left once" },
  ];

  const validation = React.useMemo(() => {
    if (pageMode === "all") return { valid: true };
    return parsePageRanges(customPages);
  }, [pageMode, customPages]);

  return (
    <div className="space-y-6">
      <div>
        <label className="text-sm font-semibold text-zinc-900 dark:text-zinc-100 block mb-3">
          2. Rotation Angle
        </label>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {angleOptions.map((opt) => {
            const isSelected = angle === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                disabled={disabled}
                onClick={() => onAngleChange(opt.value)}
                className={cn(
                  "flex flex-col items-center justify-center p-3.5 rounded-xl border text-center transition-all",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                  isSelected
                    ? "border-brand-600 bg-brand-50/50 dark:bg-brand-950/30 text-brand-700 dark:text-brand-300 ring-1 ring-brand-600"
                    : "border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-zinc-700 dark:text-zinc-300 hover:border-zinc-300 dark:hover:border-zinc-700",
                  disabled && "opacity-50 cursor-not-allowed"
                )}
              >
                <RotateCw
                  className={cn(
                    "w-5 h-5 mb-1.5 transition-transform",
                    opt.value === 90 && "rotate-90",
                    opt.value === 180 && "rotate-180",
                    opt.value === 270 && "-rotate-90",
                    isSelected ? "text-brand-600" : "text-zinc-400"
                  )}
                />
                <span className="text-xs font-semibold">{opt.label}</span>
                <span className="text-[10px] text-zinc-500 mt-0.5">{opt.desc}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <label className="text-sm font-semibold text-zinc-900 dark:text-zinc-100 block mb-3">
          3. Target Pages
        </label>
        <div className="space-y-3">
          <div className="flex items-center gap-6">
            <label className="flex items-center gap-2 cursor-pointer text-sm text-zinc-700 dark:text-zinc-300">
              <input
                type="radio"
                name="pageMode"
                value="all"
                checked={pageMode === "all"}
                disabled={disabled}
                onChange={() => onPageModeChange("all")}
                className="text-brand-600 focus:ring-brand-500"
              />
              <span>Rotate all pages</span>
            </label>

            <label className="flex items-center gap-2 cursor-pointer text-sm text-zinc-700 dark:text-zinc-300">
              <input
                type="radio"
                name="pageMode"
                value="custom"
                checked={pageMode === "custom"}
                disabled={disabled}
                onChange={() => onPageModeChange("custom")}
                className="text-brand-600 focus:ring-brand-500"
              />
              <span>Selective pages / ranges</span>
            </label>
          </div>

          {pageMode === "custom" && (
            <div className="space-y-2 pt-1">
              <input
                type="text"
                disabled={disabled}
                value={customPages}
                onChange={(e) => onCustomPagesChange(e.target.value)}
                placeholder="e.g. 1, 3-5, 8"
                aria-label="Custom page numbers or ranges"
                className={cn(
                  "w-full rounded-lg border px-3.5 py-2 text-sm bg-white dark:bg-zinc-900 text-zinc-900 dark:text-zinc-100 placeholder:text-zinc-400",
                  "focus:outline-none focus:ring-2 focus:ring-brand-500",
                  validation.valid
                    ? "border-zinc-300 dark:border-zinc-700"
                    : "border-red-400 dark:border-red-600 bg-red-50/20"
                )}
              />
              <p className="text-xs text-zinc-500">
                Specify comma-separated page numbers or ranges. Example:{" "}
                <code className="px-1 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300">
                  1, 3-5, 8
                </code>
              </p>

              {!validation.valid && (
                <div
                  role="alert"
                  className="flex items-center gap-2 text-xs text-red-600 dark:text-red-400"
                >
                  <AlertCircle className="w-3.5 h-3.5 flex-shrink-0" />
                  <span>{validation.error}</span>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
