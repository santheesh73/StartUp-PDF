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
            <li>Files can no longer be downloaded 60 minutes after they were stored. They are removed from the disk within about five minutes after that. If you cancel a job, its unfinished result is deleted at once; the uploaded file stays until it expires.</li>
            <li>The server also stores each job&apos;s file name, tool, status and result details in its database for 120 minutes.</li>
            <li>To limit abuse, the server briefly stores your network address, or your account if you are signed in, with the number of your recent requests. It also stores an unreadable fingerprint of your address with your files, to limit how much storage one person can use.</li>
            <li>The server counts how many jobs each tool ran, how many failed and how long they took. These totals are kept, and contain nothing about you or your files.</li>
          </ul>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">3. Passwords and signing keys</h2>
          <p className="mt-2 leading-relaxed">
            A job&apos;s settings can contain a PDF password, a private signing key or text to redact. They are
            encrypted before they are stored, in a separate table, and deleted as soon as the job succeeds,
            fails, is cancelled or expires. They are never written to the server&apos;s logs.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">4. Your account</h2>
          <ul className="list-disc pl-6 mt-2 space-y-1">
            <li>For an account we store your email address, a protected (hashed) form of your password and the time you signed up. They stay on the server until the account is removed. There is no button for that yet.</li>
            <li>While you are signed in, one cookie keeps your session for up to 24 hours. It is needed for the sign-in only, and scripts cannot read it.</li>
            <li>Your browser also stores a mark that you are signed in. It contains no personal data, and signing out removes it.</li>
          </ul>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">5. Mobile app</h2>
          <p className="mt-2 leading-relaxed">
            The mobile app is in development and has not been released.
          </p>
        </section>

        <section>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">6. AI features</h2>
          <p className="mt-2 leading-relaxed">
            The AI Summarizer and Translate PDF are not available yet. They will ask for your consent
            each time before any document text is sent to an AI provider.
          </p>
        </section>
      </div>
    </div>
  );
}
