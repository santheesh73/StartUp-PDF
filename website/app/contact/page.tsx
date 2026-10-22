"use client";

import { Button } from "@/components/ui/button";

export default function ContactPage() {
  return (
    <div className="max-w-2xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
      <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight mb-4">
        Contact & Feedback
      </h1>
      <p className="text-zinc-600 dark:text-zinc-400 mb-8 leading-relaxed">
        Have architectural feedback, bug reports, or questions about the Startup-PDF open-source roadmap?
        We welcome community input.
      </p>

      <form className="space-y-6" onSubmit={(e) => e.preventDefault()}>
        <div>
          <label className="block text-sm font-medium mb-2 text-zinc-700 dark:text-zinc-300">
            Email Address
          </label>
          <input
            type="email"
            placeholder="you@domain.com"
            disabled
            className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800/50 px-4 py-2 text-sm text-zinc-500 cursor-not-allowed"
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2 text-zinc-700 dark:text-zinc-300">
            Message
          </label>
          <textarea
            rows={4}
            placeholder="Feedback form is disabled during Phase 1 repository foundation..."
            disabled
            className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800/50 px-4 py-2 text-sm text-zinc-500 cursor-not-allowed"
          />
        </div>

        <div className="pt-2">
          <Button disabled className="w-full">
            Submit Feedback (Phase 1 Baseline)
          </Button>
        </div>
      </form>
    </div>
  );
}
