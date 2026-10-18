import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function HomePage() {
  return (
    <div className="flex flex-col items-center">
      {/* Hero Section */}
      <section className="w-full py-20 px-4 sm:px-6 lg:px-8 text-center max-w-5xl mx-auto">
        <div className="inline-flex items-center rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700 dark:border-brand-900 dark:bg-brand-950 dark:text-brand-300 mb-6">
          Phase 1 Foundation — Architecture & Contracts Verified
        </div>
        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-zinc-900 dark:text-zinc-50">
          The Privacy-First PDF Productivity Platform
        </h1>
        <p className="mt-6 text-lg sm:text-xl text-zinc-600 dark:text-zinc-400 max-w-3xl mx-auto leading-relaxed">
          Startup-PDF is engineered for document confidentiality. Our mobile app operates
          entirely offline, and our browser workspace provides transparent, contract-validated
          PDF processing without tracking or hidden data extraction.
        </p>
        <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
          <Link href="/workspace">
            <Button size="lg">Explore Workspace Foundation</Button>
          </Link>
          <Link href="/features">
            <Button variant="outline" size="lg">Browse 33 Planned Tools</Button>
          </Link>
        </div>
      </section>

      {/* Core Architectural Pillars */}
      <section className="w-full py-16 bg-zinc-50 dark:bg-zinc-900/50 border-t border-b border-zinc-200 dark:border-zinc-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-12">
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">Built on Non-Negotiable Principles</h2>
            <p className="mt-2 text-zinc-500">Every design decision balances performance with absolute user trust.</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <Card>
              <CardHeader>
                <div className="w-10 h-10 rounded-lg bg-emerald-100 dark:bg-emerald-950 flex items-center justify-center text-emerald-600 font-bold mb-2">
                  1
                </div>
                <CardTitle>Strictly Local on Mobile</CardTitle>
                <CardDescription>
                  Supported mobile operations execute 100% on-device. No network access is required,
                  and failure never silently triggers a server fallback.
                </CardDescription>
              </CardHeader>
            </Card>

            <Card>
              <CardHeader>
                <div className="w-10 h-10 rounded-lg bg-blue-100 dark:bg-blue-950 flex items-center justify-center text-blue-600 font-bold mb-2">
                  2
                </div>
                <CardTitle>Transparent Online Workspace</CardTitle>
                <CardDescription>
                  When browser workflows require server processing, data transfer is explicit,
                  strictly validated via OpenAPI contracts, and auto-cleaned after processing.
                </CardDescription>
              </CardHeader>
            </Card>

            <Card>
              <CardHeader>
                <div className="w-10 h-10 rounded-lg bg-purple-100 dark:bg-purple-950 flex items-center justify-center text-purple-600 font-bold mb-2">
                  3
                </div>
                <CardTitle>No Mocked Functionality</CardTitle>
                <CardDescription>
                  Features are only advertised as available once verified by real native or backend engines.
                  We report capability and feasibility with complete honesty.
                </CardDescription>
              </CardHeader>
            </Card>
          </div>
        </div>
      </section>
    </div>
  );
}
