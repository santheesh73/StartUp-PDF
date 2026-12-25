import { Metadata } from "next";
import { AuthForm } from "@/components/auth/auth-form";
import { safeReturnPath } from "@/lib/return-path";

export const metadata: Metadata = { title: "Create an account — Startup-PDF" };

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ next?: string | string[] }>;
}) {
  const { next } = await searchParams;
  return <AuthForm mode="sign-up" next={safeReturnPath(typeof next === "string" ? next : null)} />;
}
