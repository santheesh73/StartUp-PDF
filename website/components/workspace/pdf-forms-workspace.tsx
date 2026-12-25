"use client";

import * as React from "react";
import { FileSearch, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/types";
import { errorHelp } from "@/lib/error-help";
import { FormField, FormInspectionResponse } from "@/lib/schemas/document";
import { Alert } from "./alert";
import { Problem } from "./job-progress";

export type FormValues = Record<string, string | boolean>;

export interface PdfFormsWorkspaceProps {
  file: File | null;
  /** Uploads the file, unless that has already been done. */
  upload: () => Promise<string>;
  /** Only the fields that the user has changed. */
  values: FormValues;
  onValuesChange: (values: FormValues) => void;
  flatten: boolean;
  onFlattenChange: (flatten: boolean) => void;
  disabled?: boolean;
}

const control =
  "w-full rounded-md border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 disabled:opacity-50";

export function PdfFormsWorkspace({
  file,
  upload,
  values,
  onValuesChange,
  flatten,
  onFlattenChange,
  disabled = false,
}: PdfFormsWorkspaceProps) {
  const [form, setForm] = React.useState<FormInspectionResponse | null>(null);
  const [isReading, setIsReading] = React.useState(false);
  const [problem, setProblem] = React.useState<Problem | null>(null);

  const read = async () => {
    setIsReading(true);
    setProblem(null);
    try {
      setForm(await apiClient.inspectForms(await upload()));
    } catch (err) {
      setProblem({
        message: err instanceof Error ? err.message : "The form could not be read.",
        code: err instanceof ApiError ? err.code : undefined,
      });
    } finally {
      setIsReading(false);
    }
  };

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-5">
      <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">2. Fill in the form</h2>

      {problem && <Alert message={problem.message} help={errorHelp(problem.code)} code={problem.code} />}

      {!form ? (
        <div className="space-y-2">
          <Button type="button" variant="outline" onClick={read} disabled={!file || isReading || disabled} className="gap-2">
            {isReading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileSearch className="w-4 h-4" />}
            Upload and read the form
          </Button>
          <p className="text-xs text-zinc-500">
            The file is uploaded to our server to find its fields.
          </p>
        </div>
      ) : form.fields.length === 0 ? (
        <Alert message="This document has no form fields." help={errorHelp("NO_FORM_FIELDS")} />
      ) : (
        <>
          {form.warnings.map((warning) => (
            <p key={warning} className="text-xs text-amber-700 dark:text-amber-300">
              {warning}
            </p>
          ))}
          <div className="space-y-4 max-h-[480px] overflow-y-auto p-1">
            {form.fields.map((field) => (
              <FormFieldInput
                key={field.name}
                field={field}
                value={values[field.name] ?? field.value ?? ""}
                onChange={(value) => onValuesChange({ ...values, [field.name]: value })}
                disabled={disabled}
              />
            ))}
          </div>
          <div className="flex items-start gap-2.5 pt-3 border-t border-zinc-100 dark:border-zinc-800">
            <input
              id="form-flatten"
              type="checkbox"
              checked={flatten}
              onChange={(event) => onFlattenChange(event.target.checked)}
              disabled={disabled}
              className="mt-0.5 rounded border-zinc-300 text-brand-600"
            />
            <Label htmlFor="form-flatten" className="font-normal leading-snug">
              Make the answers part of the page, so that the form can no longer be changed
            </Label>
          </div>
        </>
      )}
    </div>
  );
}

function FormFieldInput({
  field,
  value,
  onChange,
  disabled,
}: {
  field: FormField;
  value: string | boolean;
  onChange: (value: string | boolean) => void;
  disabled: boolean;
}) {
  const id = `field-${field.objectId}`;
  const locked = disabled || field.readOnly;
  const label = (
    <Label htmlFor={id} requiredIndicator={field.required} className="leading-snug">
      {field.name}
      {field.page ? <span className="ml-2 text-xs font-normal text-zinc-500">page {field.page}</span> : null}
      {field.readOnly ? <span className="ml-2 text-xs font-normal text-zinc-500">read-only</span> : null}
    </Label>
  );

  if (field.fieldType === "checkbox") {
    return (
      <div className="flex items-center gap-2.5">
        <input
          id={id}
          type="checkbox"
          checked={value === true}
          onChange={(event) => onChange(event.target.checked)}
          disabled={locked}
          className="rounded border-zinc-300 text-brand-600"
        />
        {label}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {label}
      {["dropdown", "listbox", "radio"].includes(field.fieldType) ? (
        <select
          id={id}
          value={String(value)}
          onChange={(event) => onChange(event.target.value)}
          disabled={locked}
          className={`${control} h-10`}
        >
          {!field.options.includes(String(value)) && <option value={String(value)}>{String(value) || "Choose"}</option>}
          {field.options.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
      ) : field.fieldType !== "text" ? (
        <p className="text-xs text-zinc-500">
          {field.fieldType === "signature" ? "Use Sign PDF to sign the document." : "This field cannot be filled in here."}
        </p>
      ) : field.multiline ? (
        <textarea
          id={id}
          rows={3}
          value={String(value)}
          onChange={(event) => onChange(event.target.value)}
          disabled={locked}
          className={control}
        />
      ) : (
        <Input id={id} value={String(value)} onChange={(event) => onChange(event.target.value)} disabled={locked} />
      )}
    </div>
  );
}
