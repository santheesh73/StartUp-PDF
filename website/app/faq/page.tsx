export default function FaqPage() {
  const faqs = [
    {
      q: "Which tools can I use today?",
      a: "The Tools page shows the current status of all 33 tools. A tool is marked ready only after it has passed tests on real files.",
    },
    {
      q: "Does the mobile app need an internet connection?",
      a: "The mobile app is still in development. Its local tools are built to run on your device, and it must never upload a file without asking you.",
    },
    {
      q: "What happens to files I upload to the website?",
      a: "They are processed on our server and deleted automatically after a fixed time. The Privacy page describes this in detail.",
    },
    {
      q: "Why are some tools marked 'In Development' or 'Planned'?",
      a: "They have not passed our tests on real files yet, so we do not offer them.",
    },
    {
      q: "Is Startup-PDF open source?",
      a: "Yes. Startup-PDF is released under the MIT License. We do not use AGPL or GPL libraries.",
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
