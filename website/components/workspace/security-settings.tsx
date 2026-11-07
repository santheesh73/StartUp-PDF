"use client";

import * as React from "react";
import { Lock, Unlock, ShieldAlert, Wrench, Search, AlertCircle } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export interface SecuritySettingsProps {
  toolId: string;
  password?: string;
  onPasswordChange?: (val: string) => void;
  confirmPassword?: string;
  onConfirmPasswordChange?: (val: string) => void;
  targetText?: string;
  onTargetTextChange?: (val: string) => void;
  language?: string;
  onLanguageChange?: (val: string) => void;
  isConfirmed?: boolean;
  onConfirmedChange?: (val: boolean) => void;
  disabled?: boolean;
}

export function SecuritySettings({
  toolId,
  password = "",
  onPasswordChange,
  confirmPassword = "",
  onConfirmPasswordChange,
  targetText = "",
  onTargetTextChange,
  language = "eng",
  onLanguageChange,
  isConfirmed = false,
  onConfirmedChange,
  disabled = false,
}: SecuritySettingsProps) {
  if (toolId === "protect-pdf") {
    return (
      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-4">
        <div className="flex items-center gap-2 text-zinc-900 dark:text-zinc-100 font-semibold text-sm">
          <Lock className="w-4 h-4 text-emerald-600" />
          <span>Document Encryption Settings</span>
        </div>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Encrypts the document with standard ISO 32000-1 128-bit security. Passwords are never logged or stored.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <Label htmlFor="sec-password">Document Password</Label>
            <Input
              id="sec-password"
              type="password"
              placeholder="Enter password..."
              value={password}
              onChange={(e) => onPasswordChange?.(e.target.value)}
              disabled={disabled}
              autoComplete="new-password"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="sec-confirm-password">Confirm Password</Label>
            <Input
              id="sec-confirm-password"
              type="password"
              placeholder="Confirm password..."
              value={confirmPassword}
              onChange={(e) => onConfirmPasswordChange?.(e.target.value)}
              disabled={disabled}
              autoComplete="new-password"
            />
          </div>
        </div>

        {password && confirmPassword && password !== confirmPassword && (
          <p className="text-xs text-red-600 dark:text-red-400 font-medium">
            Passwords do not match.
          </p>
        )}
      </div>
    );
  }

  if (toolId === "unlock-pdf") {
    return (
      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-4">
        <div className="flex items-center gap-2 text-zinc-900 dark:text-zinc-100 font-semibold text-sm">
          <Unlock className="w-4 h-4 text-amber-600" />
          <span>Authorized Decryption</span>
        </div>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Provide the authorized User or Owner password to remove the encryption dictionary and decrypt streams.
        </p>

        <div className="space-y-1.5 max-w-md">
          <Label htmlFor="unlock-password">Document Password</Label>
          <Input
            id="unlock-password"
            type="password"
            placeholder="Enter decryption password..."
            value={password}
            onChange={(e) => onPasswordChange?.(e.target.value)}
            disabled={disabled}
            autoComplete="current-password"
          />
        </div>
      </div>
    );
  }

  if (toolId === "redact-pdf") {
    return (
      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-4">
        <div className="flex items-center gap-2 text-zinc-900 dark:text-zinc-100 font-semibold text-sm">
          <ShieldAlert className="w-4 h-4 text-red-600" />
          <span>Permanent Content Redaction</span>
        </div>
        <div className="rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 p-3 flex gap-2.5 text-xs text-amber-800 dark:text-amber-200">
          <AlertCircle className="w-4 h-4 shrink-0 text-amber-600 dark:text-amber-400 mt-0.5" />
          <div>
            <strong>Destructive Content Purge:</strong> Redaction permanently removes the underlying text
            glyphs, metadata, and stream objects. This is mathematically irreversible.
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="redact-target">Sensitive Text to Purge</Label>
          <Input
            id="redact-target"
            type="text"
            placeholder="e.g. Confidential, John Doe, 123-45-6789..."
            value={targetText}
            onChange={(e) => onTargetTextChange?.(e.target.value)}
            disabled={disabled}
          />
        </div>

        <label className="flex items-start gap-2 pt-2 cursor-pointer text-xs text-zinc-700 dark:text-zinc-300">
          <input
            type="checkbox"
            checked={isConfirmed}
            onChange={(e) => onConfirmedChange?.(e.target.checked)}
            disabled={disabled}
            className="rounded border-zinc-300 dark:border-zinc-700 mt-0.5"
          />
          <span>I understand that redaction permanently purges the underlying content from the PDF.</span>
        </label>
      </div>
    );
  }

  if (toolId === "repair-pdf") {
    return (
      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-3">
        <div className="flex items-center gap-2 text-zinc-900 dark:text-zinc-100 font-semibold text-sm">
          <Wrench className="w-4 h-4 text-blue-600" />
          <span>Controlled PDF Recovery</span>
        </div>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Scans corrupted files for recoverable indirect objects, reconstructs broken cross-reference tables
          (XRef), repairs damaged document catalogs, and synthesizes standard ISO 32000-1 output.
        </p>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          <strong>Note:</strong> Recovery is best-effort. Irreversibly zeroed or missing byte streams cannot be reconstructed.
        </p>
      </div>
    );
  }

  if (toolId === "ocr-pdf") {
    return (
      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-4">
        <div className="flex items-center gap-2 text-zinc-900 dark:text-zinc-100 font-semibold text-sm">
          <Search className="w-4 h-4 text-purple-600" />
          <span>Searchable PDF & OCR Settings</span>
        </div>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Inspects pages for extractable text and creates an invisible, searchable text layer aligned over scanned images.
        </p>

        <div className="space-y-1.5 max-w-xs">
          <Label htmlFor="ocr-lang">Primary Document Language</Label>
          <select
            id="ocr-lang"
            value={language}
            onChange={(e) => onLanguageChange?.(e.target.value)}
            disabled={disabled}
            className="w-full text-xs rounded-md border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 p-2 text-zinc-900 dark:text-zinc-100"
          >
            <option value="eng">English (eng)</option>
            <option value="fra">French (fra)</option>
            <option value="deu">German (deu)</option>
            <option value="spa">Spanish (spa)</option>
            <option value="ita">Italian (ita)</option>
          </select>
        </div>
      </div>
    );
  }

  return null;
}
