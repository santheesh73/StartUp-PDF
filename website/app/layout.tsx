import type { Metadata } from "next";
import { connection } from "next/server";
import { Navbar } from "@/components/layout/navbar";
import { SessionProvider } from "@/components/auth/session";
import { Footer } from "@/components/layout/footer";
import "./globals.css";

export const metadata: Metadata = {
  title: "Startup-PDF — Privacy-First PDF Productivity",
  description:
    "An open, privacy-focused PDF platform featuring tools that are tested on real files.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  await connection(); // The pages carry the nonce of proxy.ts, so each request renders them
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col bg-white text-zinc-900 antialiased dark:bg-zinc-950 dark:text-zinc-50">
        <SessionProvider>
          <Navbar />
          <main className="flex-1">{children}</main>
        </SessionProvider>
        <Footer />
      </body>
    </html>
  );
}
