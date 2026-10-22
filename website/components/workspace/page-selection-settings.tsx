"use client";

import * as React from "react";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export interface PageSelectionSettingsProps {
  toolId: string;
  value: string;
  onChange: (val: string) => void;
  disabled?: boolean;
}

export function PageSelectionSettings({
  toolId,
  value,
  onChange,
  disabled = false,
}: PageSelectionSettingsProps) {
  let title = "Page Configuration";
  let description = "Specify the target page range or sequence.";
  let placeholder = "e.g. 1, 3-5, 8";

  if (toolId === "remove-pages") {
    title = "Pages to Remove";
    description = "Enter 1-based page numbers or ranges to remove from the document. At least one page must remain.";
    placeholder = "e.g. 2, 4 or odd or 2-4";
  } else if (toolId === "extract-pages") {
    title = "Pages to Extract";
    description = "Enter 1-based page numbers or ranges to extract into a new document in the desired order.";
    placeholder = "e.g. 1, 3-5";
  } else if (toolId === "organize-pages") {
    title = "New Page Sequence";
    description = "Enter the new permutation order for all document pages.";
    placeholder = "e.g. 3, 1, 2";
  }

  return (
    <Card className="p-6">
      <CardHeader className="p-0 mb-4">
        <CardTitle className="text-base font-semibold">{title}</CardTitle>
        <CardDescription className="text-xs text-zinc-500">{description}</CardDescription>
      </CardHeader>

      <div className="space-y-3">
        <label
          htmlFor="page-selection-input"
          className="text-xs font-semibold text-zinc-700 dark:text-zinc-300 block"
        >
          Page Expression
        </label>
        <Input
          id="page-selection-input"
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
          disabled={disabled}
          className="w-full text-sm font-mono"
        />
        <p className="text-[11px] text-zinc-500">
          Supports single pages (<code>1</code>), contiguous ranges (<code>1-3</code>), comma or semicolon lists (<code>1, 3; 5</code>), and keywords (<code>odd</code>, <code>even</code>).
        </p>
      </div>
    </Card>
  );
}
