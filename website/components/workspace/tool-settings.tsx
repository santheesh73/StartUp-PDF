"use client";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utilities/cn";
import { Field, FieldValue, ToolOptions, Values, fieldError, visibleFields } from "@/lib/tool-options";
import { DrawingField } from "./drawing-field";

const control =
  "w-full rounded-md border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 disabled:opacity-50";

export interface ToolSettingsProps {
  options: ToolOptions;
  values: Values;
  onChange: (values: Values) => void;
  disabled?: boolean;
}

export function ToolSettings({ options, values, onChange, disabled = false }: ToolSettingsProps) {
  const fields = visibleFields(options, values);

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-5">
      <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">2. Settings</h2>
      {fields.length === 0 ? (
        <p className="text-xs text-zinc-500">This tool needs no settings.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-5">
          {fields.map((field) => (
            <SettingsField
              key={field.name}
              field={field}
              value={values[field.name]}
              onChange={(value) => onChange({ ...values, [field.name]: value })}
              disabled={disabled}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function SettingsField({
  field,
  value,
  onChange,
  disabled,
}: {
  field: Field;
  value: FieldValue;
  onChange: (value: FieldValue) => void;
  disabled: boolean;
}) {
  const id = `setting-${field.name}`;
  const text = String(value);

  if (field.kind === "checkbox") {
    return (
      <div className="flex items-start gap-2.5 sm:col-span-2">
        <input
          id={id}
          type="checkbox"
          checked={value === true}
          onChange={(event) => onChange(event.target.checked)}
          disabled={disabled}
          className="mt-0.5 rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
        />
        <Label htmlFor={id} className="text-sm font-normal leading-snug">
          {field.label}
        </Label>
      </div>
    );
  }

  // An empty field is not wrong yet. The start button says what is missing.
  const error = text.trim() ? fieldError(field, value) : null;
  const note = error ?? field.hint;
  const common = {
    id,
    disabled,
    "aria-describedby": note ? `${id}-note` : undefined,
    "aria-invalid": error ? true : undefined,
  };
  const isWide = !["number", "select", "password"].includes(field.kind);

  return (
    <div className={cn("space-y-2", isWide && "sm:col-span-2")}>
      <Label htmlFor={id} requiredIndicator={field.required}>
        {field.label}
      </Label>
      {field.kind === "select" ? (
        <select {...common} value={text} onChange={(e) => onChange(e.target.value)} className={cn(control, "h-10")}>
          {field.options?.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      ) : field.kind === "textarea" ? (
        <textarea
          {...common}
          rows={3}
          value={text}
          onChange={(e) => onChange(e.target.value)}
          autoComplete="off"
          spellCheck={false}
          className={control}
        />
      ) : field.kind === "drawing" ? (
        <DrawingField
          id={id}
          label="Draw your signature here"
          isEmpty={!text}
          onStroke={(_, image) => onChange(image())}
          onClear={() => onChange("")}
          disabled={disabled}
        />
      ) : field.kind === "image" ? (
        <>
          <input
            {...common}
            type="file"
            accept="image/png,image/jpeg"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (!file) return onChange("");
              const reader = new FileReader();
              reader.onload = () => onChange(String(reader.result));
              reader.readAsDataURL(file);
            }}
            className="block text-xs"
          />
          {text && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={text} alt="Your signature" className="max-h-20 object-contain bg-white" />
          )}
        </>
      ) : (
        <Input
          {...common}
          type={field.kind === "number" || field.kind === "password" ? field.kind : "text"}
          value={text}
          onChange={(e) => onChange(e.target.value)}
          min={field.min}
          max={field.max}
          step="any"
          maxLength={field.maxLength}
          autoComplete={field.kind === "password" ? "new-password" : "off"}
          error={Boolean(error)}
        />
      )}
      {note && (
        <p
          id={`${id}-note`}
          className={cn("text-xs leading-relaxed", error ? "text-red-600 dark:text-red-400" : "text-zinc-500")}
        >
          {note}
        </p>
      )}
    </div>
  );
}
