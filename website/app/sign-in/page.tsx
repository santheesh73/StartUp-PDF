import { Metadata } from "next";
import { AuthForm } from "@/components/auth/auth-form";
import { safeReturnPath } from "@/lib/return-path";

export const metadata: Metadata = { title: "Sign in — Startup-PDF" };

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ next?: string | string[] }>;
}) {
  const { next } = await searchParams;
  return <AuthForm mode="sign-in" next={safeReturnPath(typeof next === "string" ? next : null)} />;
}
