export default function FaqPage() {
  const faqs = [
    {
      q: "What phase is the Startup-PDF project currently in?",
      a: "Startup-PDF is in Phase 1 (Repository Foundation, Technology Stack, Architecture & Technical Feasibility). The baseline architectures for mobile, web, and backend have been established and shared contracts defined.",
    },
    {
      q: "Does the mobile application require an active internet connection?",
      a: "No. Local mobile tools are engineered to execute offline on device. Our non-negotiable architectural rule prohibits silent cloud fallbacks: if an operation cannot be completed locally, it will never quietly upload your file to an external server.",
    },
    {
      q: "How does the online website workspace handle uploaded files?",
      a: "Files submitted to the web workspace are validated against strict OpenAPI schemas, processed inside isolated temporary workspaces, and purged according to our automated file retention schedule.",
    },
    {
      q: "Why are some tools marked 'Under Evaluation' or 'Planned'?",
      a: "In compliance with our engineering honesty principles, we do not mark any feature as 'implemented' or 'verified' until its native or backend processing engine has been compiled, executed, and verified against real PDF test suites.",
    },
    {
      q: "Is Startup-PDF open source?",
      a: "Yes. Startup-PDF foundation code is licensed under the permissive MIT License. Engine integrations are audited to prevent restrictive or viral copyleft license issues.",
    },
  ];

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
      <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight mb-8">
        Frequently Asked Questions
      </h1>

      <div className="space-y-6">
        {faqs.map((faq, i) => (
          <div
            key={i}
            className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900"
          >
            <h3 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">{faq.q}</h3>
            <p className="mt-2 text-zinc-600 dark:text-zinc-400 text-sm leading-relaxed">{faq.a}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
