"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Button } from "@/components/ui/button";
import { signInPath } from "@/lib/return-path";
import { useSession } from "./session";

export function AccountMenu() {
  const { status, email, signOut } = useSession();
  const pathname = usePathname();
  const [error, setError] = React.useState(false);

  if (status === "loading") return null;
  if (status === "signed-out") {
    return (
      <Link href={signInPath(pathname)}>
        <Button variant="ghost" size="sm">
          Sign in
        </Button>
      </Link>
    );
  }
  return (
    <>
      <span
        className="hidden sm:inline max-w-[12rem] truncate text-xs text-zinc-500"
        title={email ?? undefined}
      >
        {error ? "Sign-out failed. Try again." : email}
      </span>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => {
          setError(false);
          signOut().catch(() => setError(true));
        }}
      >
        Sign out
      </Button>
    </>
  );
}
