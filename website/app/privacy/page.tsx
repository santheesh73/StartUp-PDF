export default function PrivacyPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
      <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight mb-8">
        Privacy & Data Confidentiality Policy
      </h1>

      <div className="prose dark:prose-invert max-w-none space-y-8 text-zinc-700 dark:text-zinc-300">
        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">1. Core Philosophy</h2>
          <p className="mt-2 leading-relaxed">
            Startup-PDF treats every document as strictly confidential and proprietary to the user.
            Our software does not monetize document data, perform covert telemetry, or extract metadata
            without explicit user interaction.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">2. Mobile App: Offline by Default</h2>
          <p className="mt-2 leading-relaxed">
            The Startup-PDF mobile application is designed to operate without internet connectivity.
            All document rendering, page reorganization, compression, and basic editing happen directly
            on your mobile hardware. At no point does a failed local operation secretly relay your file
            to a cloud server.
          </p>
        </section>

        <section id="retention">
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">3. Online Web Workspace & Retention</h2>
          <p className="mt-2 leading-relaxed">
            When you use the online browser workspace to process complex documents via the backend API:
          </p>
          <ul className="list-disc pl-6 mt-2 space-y-1">
            <li>Files are transmitted solely over TLS encrypted connections.</li>
            <li>Files are isolated in temporary scratch directories keyed by unique UUIDs.</li>
            <li>Input files and rendered outputs are scheduled for automatic hard deletion after 60 minutes or immediately upon job cancellation.</li>
            <li>We do not retain copies or backups of processed customer documents.</li>
          </ul>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">4. Passwords & Cryptographic Keys</h2>
          <p className="mt-2 leading-relaxed">
            Passwords entered to unlock encrypted PDFs and private signing keys used for digital signatures
            are held solely in volatile memory for the duration of the cryptographic operation.
            They are never logged, persisted to disk, or transmitted to analytics services.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">5. AI Features & Explicit Consent</h2>
          <p className="mt-2 leading-relaxed">
            Features utilizing Large Language Models (AI Summarizer, PDF Translation) will require
            an explicit user confirmation dialog on every execution before document text is sent to an
            AI inference provider.
          </p>
        </section>
      </div>
    </div>
  );
}
