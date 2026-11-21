"use client";

import * as React from "react";
import { CheckSquare, AlertTriangle, FileText, ShieldAlert } from "lucide-react";
import { Input } from "@/components/ui/input";
import { FormField } from "@/lib/schemas/document";

export interface PdfFormsWorkspaceProps {
  fields: FormField[];
  formValues: Record<string, string | boolean>;
  onFormValuesChange: (values: Record<string, string | boolean>) => void;
  flatten: boolean;
  onFlattenChange: (flatten: boolean) => void;
  isInspecting?: boolean;
  hasXfa?: boolean;
  warnings?: string[];
  disabled?: boolean;
}

export function PdfFormsWorkspace({
  fields,
  formValues,
  onFormValuesChange,
  flatten,
  onFlattenChange,
  isInspecting = false,
  hasXfa = false,
  warnings = [],
  disabled = false,
}: PdfFormsWorkspaceProps) {
  const handleFieldChange = (fieldName: string, value: string | boolean) => {
    onFormValuesChange({
      ...formValues,
      [fieldName]: value,
    });
  };

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-6">
      {/* Header Info */}
      <div className="flex items-center justify-between pb-3 border-b border-zinc-100 dark:border-zinc-800">
        <div className="flex items-center gap-2">
          <CheckSquare className="w-5 h-5 text-brand-600" />
          <h3 className="font-semibold text-sm text-zinc-900 dark:text-zinc-100">
            Interactive PDF Form Fields
          </h3>
        </div>
        <span className="text-xs px-2.5 py-1 rounded-full font-medium bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400">
          {fields.length} {fields.length === 1 ? "field detected" : "fields detected"}
        </span>
      </div>

      {/* XFA Warning if dynamic XML Form */}
      {hasXfa && (
        <div className="flex items-start gap-3 p-3.5 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/60 text-xs text-amber-800 dark:text-amber-300">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
          <div>
            <p className="font-semibold">Dynamic Adobe XFA Form Detected</p>
            <p className="text-amber-700/90 dark:text-amber-300/80 leading-relaxed">
              This document contains dynamic XML Forms Architecture (XFA) streams. Startup-PDF operates on standard
              ISO 32000-1 AcroForm dictionaries. Standard AcroForm fields will be populated, but proprietary dynamic
              scripting may require Adobe Acrobat.
            </p>
          </div>
        </div>
      )}

      {/* General Warnings */}
      {warnings.length > 0 && !hasXfa && (
        <div className="flex items-start gap-3 p-3 rounded-lg bg-zinc-50 dark:bg-zinc-800/60 border border-zinc-200 dark:border-zinc-700 text-xs text-zinc-700 dark:text-zinc-300">
          <ShieldAlert className="w-4 h-4 shrink-0 text-amber-600 mt-0.5" />
          <div className="space-y-0.5">
            {warnings.map((w, idx) => (
              <p key={idx}>{w}</p>
            ))}
          </div>
        </div>
      )}

      {/* Form Fields List */}
      {isInspecting ? (
        <div className="py-8 text-center text-xs text-zinc-500 space-y-2">
          <div className="animate-spin w-5 h-5 border-2 border-brand-600 border-t-transparent rounded-full mx-auto" />
          <p>Analyzing document structure for AcroForm fields...</p>
        </div>
      ) : fields.length === 0 ? (
        <div className="py-6 text-center text-xs text-zinc-500 space-y-2">
          <FileText className="w-8 h-8 mx-auto text-zinc-400" />
          <p className="font-medium text-zinc-700 dark:text-zinc-300">No AcroForm Fields Discovered</p>
          <p className="text-zinc-400 max-w-sm mx-auto">
            This PDF does not appear to contain interactive form fields. You can still export or flatten the document.
          </p>
        </div>
      ) : (
        <div className="space-y-4 max-h-[360px] overflow-y-auto pr-1">
          {fields.map((field) => {
            const rawVal = formValues[field.name];
            const currentVal = rawVal !== undefined ? rawVal : (field.value ?? "");
            const isText = field.fieldType === "Tx";
            const isBtn = field.fieldType === "Btn";
            const isChoice = field.fieldType === "Ch";
            const isSig = field.fieldType === "Sig";

            return (
              <div
                key={field.name}
                className="p-3.5 rounded-lg border border-zinc-200/90 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-800/30 space-y-2"
              >
                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-zinc-900 dark:text-zinc-100">{field.name}</span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-zinc-200 dark:bg-zinc-700 text-zinc-700 dark:text-zinc-300">
                      {field.fieldType}
                    </span>
                    {field.required && (
                      <span className="text-[10px] text-red-500 font-semibold">*Required</span>
                    )}
                    {field.readOnly && (
                      <span className="text-[10px] text-zinc-400 font-medium">(Read-only)</span>
                    )}
                  </div>
                  {field.page && (
                    <span className="text-[11px] text-zinc-400">Page {field.page}</span>
                  )}
                </div>

                {/* Field Controls */}
                {isText && (
                  field.multiline ? (
                    <textarea
                      rows={2}
                      value={String(currentVal)}
                      onChange={(e) => handleFieldChange(field.name, e.target.value)}
                      disabled={disabled || field.readOnly}
                      placeholder={field.defaultValue ? String(field.defaultValue) : "Enter text..."}
                      className="w-full text-xs p-2 rounded-md border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 focus:outline-none focus:ring-1 focus:ring-brand-500"
                    />
                  ) : (
                    <Input
                      type="text"
                      value={String(currentVal)}
                      onChange={(e) => handleFieldChange(field.name, e.target.value)}
                      disabled={disabled || field.readOnly}
                      placeholder={field.defaultValue ? String(field.defaultValue) : "Enter text..."}
                      className="h-8 text-xs"
                    />
                  )
                )}

                {isBtn && (
                  <label className="flex items-center gap-2 text-xs text-zinc-700 dark:text-zinc-300 cursor-pointer pt-1">
                    <input
                      type="checkbox"
                      checked={Boolean(currentVal)}
                      onChange={(e) => handleFieldChange(field.name, e.target.checked)}
                      disabled={disabled || field.readOnly}
                      className="rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
                    />
                    <span>{field.name} (Checked)</span>
                  </label>
                )}

                {isChoice && (
                  <select
                    value={String(currentVal)}
                    onChange={(e) => handleFieldChange(field.name, e.target.value)}
                    disabled={disabled || field.readOnly}
                    className="w-full h-8 px-2.5 rounded-md border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 text-xs text-zinc-900 dark:text-zinc-100"
                  >
                    <option value="">-- Select Option --</option>
                    {field.options.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                )}

                {isSig && (
                  <p className="text-[11px] text-zinc-500 italic">
                    Digital signature widget placeholder. Cryptographic signing occurs via secure key certificates.
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Flattening Options */}
      <div className="pt-3 border-t border-zinc-100 dark:border-zinc-800 space-y-2">
        <label className="flex items-start gap-2.5 text-xs text-zinc-800 dark:text-zinc-200 cursor-pointer">
          <input
            type="checkbox"
            checked={flatten}
            onChange={(e) => onFlattenChange(e.target.checked)}
            disabled={disabled}
            className="mt-0.5 rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
          />
          <div className="space-y-0.5">
            <span className="font-semibold">Flatten Form Fields on Export</span>
            <p className="text-zinc-500 dark:text-zinc-400 text-[11px] leading-relaxed">
              Bakes form appearances directly into static page content and removes interactive AcroForm widgets.
              Preventing further modification and rendering identical visuals across all PDF readers.
            </p>
          </div>
        </label>
      </div>
    </div>
  );
}
