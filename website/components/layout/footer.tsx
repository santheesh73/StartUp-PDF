import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="container mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-8">
          <div>
            <h4 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Product</h4>
            <ul className="mt-4 space-y-2 text-sm text-zinc-600 dark:text-zinc-400">
              <li><Link href="/tools" className="hover:underline">Tools Catalog</Link></li>
              <li><Link href="/workspace" className="hover:underline">Online Workspace</Link></li>
              <li><Link href="/features" className="hover:underline">Tool Inventory</Link></li>
              <li><Link href="/download" className="hover:underline">Offline Mobile App</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Security & Trust</h4>
            <ul className="mt-4 space-y-2 text-sm text-zinc-600 dark:text-zinc-400">
              <li><Link href="/privacy" className="hover:underline">Privacy Model</Link></li>
              <li><Link href="/faq" className="hover:underline">Architecture & FAQ</Link></li>
              <li><a href="https://github.com/santheesh73/StartUp-PDF" target="_blank" rel="noreferrer" className="hover:underline">Open Source</a></li>
            </ul>
          </div>
          <div>
            <h4 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Resources</h4>
            <ul className="mt-4 space-y-2 text-sm text-zinc-600 dark:text-zinc-400">
              <li><Link href="/contact" className="hover:underline">Support & Contact</Link></li>
              <li><Link href="/privacy#retention" className="hover:underline">File Retention Policy</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Startup-PDF</h4>
            <p className="mt-4 text-xs text-zinc-500 leading-relaxed">
              Phase 7 Online Workspace. Privacy-first, local-capable PDF tools with zero silent telemetry and ISO 32000-1 verified processing.
            </p>
          </div>
        </div>
        <div className="mt-8 border-t border-zinc-200 pt-8 text-center text-xs text-zinc-500 dark:border-zinc-800">
          &copy; {new Date().getFullYear()} Startup-PDF Contributors. Released under the MIT License.
        </div>
      </div>
    </footer>
  );
}
