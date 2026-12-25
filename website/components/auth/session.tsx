"use client";

import * as React from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiClient } from "@/lib/api/client";
import { signInPath } from "@/lib/return-path";

/**
 * The access token stays in the memory of this page and the refresh token in a cookie that
 * scripts cannot read. This mark only says that a session may exist, so that visitors
 * without an account cause no needless request.
 */
const MARK = "startup-pdf-signed-in";

interface Session {
  status: "loading" | "signed-out" | "signed-in";
  email: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const SessionContext = React.createContext<Session | null>(null);

function mark(signedIn: boolean) {
  try {
    if (signedIn) localStorage.setItem(MARK, "1");
    else localStorage.removeItem(MARK);
  } catch {
    // Storage is blocked. The session then ends when the page is reloaded.
  }
}

function isMarked(): boolean {
  try {
    return localStorage.getItem(MARK) === "1";
  } catch {
    return false;
  }
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [email, setEmail] = React.useState<string | null>(null);
  const [status, setStatus] = React.useState<Session["status"]>("loading");
  const router = useRouter();
  const pathname = usePathname();

  React.useEffect(() => {
    let active = true;
    const restore = async () => {
      const renewed = isMarked() && (await apiClient.renewSession());
      return renewed ? (await apiClient.getMe()).email : null;
    };
    restore()
      .catch(() => null) // The server cannot be reached. The next request says so.
      .then((found) => {
        if (!active) return;
        setEmail(found);
        setStatus(found ? "signed-in" : "signed-out");
      });
    return () => {
      active = false;
    };
  }, []);

  React.useEffect(() => {
    apiClient.onSignInNeeded = () => {
      mark(false);
      setEmail(null);
      setStatus("signed-out");
      router.push(signInPath(pathname));
    };
    return () => {
      apiClient.onSignInNeeded = null;
    };
  }, [router, pathname]);

  const session: Session = {
    status,
    email,
    signIn: async (address, password) => {
      const started = await apiClient.login({ email: address, password });
      mark(true);
      setEmail(started.email);
      setStatus("signed-in");
    },
    signUp: async (address, password) => {
      await apiClient.register({ email: address, password });
      await session.signIn(address, password);
    },
    signOut: async () => {
      await apiClient.logout();
      mark(false);
      setEmail(null);
      setStatus("signed-out");
    },
  };

  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = React.useContext(SessionContext);
  if (!session) throw new Error("useSession needs a SessionProvider");
  return session;
}
