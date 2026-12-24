export default function PrivacyPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
      <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight mb-8">
        Privacy
      </h1>

      <div className="prose dark:prose-invert max-w-none space-y-8 text-zinc-700 dark:text-zinc-300">
        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">1. What this page covers</h2>
          <p className="mt-2 leading-relaxed">
            This page describes how the current version of Startup-PDF handles your files. It does
            not track you, show ads or sell data.
          </p>
        </section>

        <section id="retention">
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">2. Files you upload</h2>
          <ul className="list-disc pl-6 mt-2 space-y-1">
            <li>Website tools run on our server, so the file you choose is uploaded to it.</li>
            <li>Uploads and results are stored on the server&apos;s disk. They are not encrypted by the application.</li>
            <li>Files can no longer be downloaded 60 minutes after they were stored. In this version, expired files are removed from the disk when the server restarts, not at the moment they expire.</li>
            <li>The server also stores each job&apos;s file name, settings and result details in its database.</li>
          </ul>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">3. Passwords and signing keys</h2>
          <p className="mt-2 leading-relaxed">
            If you enter a PDF password or a private signing key, this version stores it in the job
            database together with the job&apos;s other settings. Do not use this version with passwords or keys
            that you use elsewhere.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">4. Mobile app</h2>
          <p className="mt-2 leading-relaxed">
            The mobile app is in development and has not been released.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">5. AI features</h2>
          <p className="mt-2 leading-relaxed">
            The AI Summarizer and Translate PDF are not available yet. They will ask for your consent
            each time before any document text is sent to an AI provider.
          </p>
        </section>
      </div>
    </div>
  );
}
