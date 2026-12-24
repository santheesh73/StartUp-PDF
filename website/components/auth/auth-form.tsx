"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { errorHelp } from "@/lib/error-help";
import { ApiError } from "@/lib/api/types";
import { useSession } from "./session";

const TEXT = {
  "sign-in": { title: "Sign in", other: "Create an account", question: "No account yet?" },
  "sign-up": { title: "Create an account", other: "Sign in", question: "Already have an account?" },
};

export function AuthForm({ mode, next }: { mode: keyof typeof TEXT; next: string }) {
  const session = useSession();
  const router = useRouter();
  const [error, setError] = React.useState<string | null>(null);
  const [isSending, setIsSending] = React.useState(false);
  const isNew = mode === "sign-up";
  const text = TEXT[mode];

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = String(data.get("email")).trim();
    const password = String(data.get("password"));
    if (isNew && password !== data.get("confirm")) {
      setError("The two passwords are not the same.");
      return;
    }
    setIsSending(true);
    setError(null);
    try {
      await (isNew ? session.signUp(email, password) : session.signIn(email, password));
      router.replace(next);
    } catch (err) {
      const help = err instanceof ApiError ? errorHelp(err.code) : undefined;
      setError([err instanceof Error ? err.message : "This did not work.", help].filter(Boolean).join(" "));
      setIsSending(false);
    }
  };

  return (
    <div className="max-w-md mx-auto px-4 sm:px-6 py-16">
      <h1 className="text-2xl sm:text-3xl font-bold tracking-tight mb-6">{text.title}</h1>
      <form
        method="post"
        onSubmit={submit}
        className="space-y-4 rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 shadow-sm"
      >
        <div className="space-y-2">
          <Label htmlFor="email">Email address</Label>
          <Input id="email" name="email" type="email" autoComplete="email" required maxLength={254} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete={isNew ? "new-password" : "current-password"}
            required
            minLength={8}
            maxLength={128}
          />
          {isNew && <p className="text-xs text-zinc-500">At least 8 characters.</p>}
        </div>
        {isNew && (
          <div className="space-y-2">
            <Label htmlFor="confirm">Repeat the password</Label>
            <Input id="confirm" name="confirm" type="password" autoComplete="new-password" required />
          </div>
        )}
        {error && (
          <div
            role="alert"
            className="flex items-start gap-2.5 p-3 rounded-lg text-xs bg-red-50 text-red-700 dark:bg-red-950/30 dark:text-red-400 border border-red-200 dark:border-red-900"
          >
            <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}
        <Button type="submit" className="w-full gap-2" disabled={isSending}>
          {isSending && <Loader2 className="w-4 h-4 animate-spin" />}
          {text.title}
        </Button>
      </form>
      <p className="mt-4 text-sm text-zinc-600 dark:text-zinc-400">
        {text.question}{" "}
        <Link
          href={`/${isNew ? "sign-in" : "sign-up"}?next=${encodeURIComponent(next)}`}
          className="font-medium text-brand-600 hover:underline"
        >
          {text.other}
        </Link>
      </p>
    </div>
  );
}
