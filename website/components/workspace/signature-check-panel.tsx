"use client";

import * as React from "react";
import { Loader2, ShieldAlert, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { SignatureVerificationResponse } from "@/lib/schemas/security";
import { Alert } from "./alert";

export function SignatureCheckPanel({ fileId, onClose }: { fileId: string; filename: string; onClose?: () => void }) {
  const [report, setReport] = React.useState<SignatureVerificationResponse | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    apiClient
      .verifySignatures(fileId)
      .then((found) => active && setReport(found))
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "The signatures could not be checked.");
      });
    return () => {
      active = false;
    };
  }, [fileId]);

  return (
    <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 space-y-4 text-xs">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Digital signatures</h3>
        <Button type="button" variant="ghost" size="sm" onClick={onClose}>
          Close
        </Button>
      </div>
      {error && <Alert message={error} />}
      {!report && !error && <Loader2 className="w-4 h-4 animate-spin" aria-label="Checking" />}
      {report?.totalSignatures === 0 && <p>This document has no digital signatures.</p>}
      {report?.signatures.map((signature) => {
        const Icon = signature.isValid ? ShieldCheck : ShieldAlert;
        return (
          <div key={signature.signatureId} className="p-3 rounded-lg border border-zinc-200 dark:border-zinc-800 space-y-1">
            <p className="flex items-center gap-2 font-semibold">
              <Icon className={signature.isValid ? "w-4 h-4 text-emerald-600" : "w-4 h-4 text-red-600"} />
              {signature.signerName}
            </p>
            <p>
              {signature.isValid
                ? "The signed content was not changed."
                : "The signature is not valid. The document may have been changed."}{" "}
              {signature.identityVerified ? "The identity is verified." : "The identity is not verified."}
            </p>
            {signature.hasPostSignatureModifications && <p>Something was added after signing.</p>}
            {signature.signingTime && <p className="text-zinc-500">Signed: {signature.signingTime}</p>}
          </div>
        );
      })}
    </div>
  );
}
