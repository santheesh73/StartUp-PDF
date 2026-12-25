import { AlertCircle } from "lucide-react";

/** What went wrong and what the user can do about it. */
export function Alert({
  message,
  help,
  code,
}: {
  message: string;
  help?: string;
  code?: string;
}) {
  return (
    <div
      role="alert"
      data-error-code={code}
      className="flex items-start gap-2.5 p-3 rounded-lg text-xs bg-red-50 text-red-700 dark:bg-red-950/30 dark:text-red-400 border border-red-200 dark:border-red-900"
    >
      <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
      <div className="space-y-1">
        <p className="font-semibold">{message}</p>
        {help && <p>{help}</p>}
      </div>
    </div>
  );
}
