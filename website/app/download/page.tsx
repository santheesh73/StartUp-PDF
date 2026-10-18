import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function DownloadPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16 text-center">
      <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight mb-4">
        Download Startup-PDF Mobile
      </h1>
      <p className="text-zinc-600 dark:text-zinc-400 max-w-xl mx-auto mb-10 leading-relaxed">
        The mobile application is currently in development (Phase 1 Foundation).
        Public app store releases will become available following engine integration in subsequent phases.
      </p>

      <div className="max-w-md mx-auto rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 p-8 bg-zinc-50 dark:bg-zinc-900/40">
        <div className="text-sm font-semibold uppercase tracking-wider text-brand-600 mb-2">
          Developer Build Instructions
        </div>
        <p className="text-xs text-zinc-500 mb-6">
          You can clone the source repository and run the Flutter application directly on an Android emulator or iOS simulator.
        </p>
        <div className="bg-zinc-900 text-zinc-100 font-mono text-left text-xs p-4 rounded-lg overflow-x-auto mb-6">
          <code>git clone &lt;repo&gt;<br />cd mobile<br />flutter pub get<br />flutter run</code>
        </div>
        <Link href="/">
          <Button variant="outline" size="sm">Back to Home</Button>
        </Link>
      </div>
    </div>
  );
}
