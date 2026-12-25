import Link from "next/link";
import { AccountMenu } from "../auth/account-menu";
import { Button } from "../ui/button";

export function Navbar() {
  return (
    <header className="sticky top-0 z-50 w-full border-b border-zinc-200 bg-white/90 backdrop-blur dark:border-zinc-800 dark:bg-zinc-950/90">
      <div className="container mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-8">
          <Link href="/" className="flex items-center gap-2 font-bold text-xl tracking-tight text-brand-600">
            <span>Startup-PDF</span>
          </Link>
          <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-zinc-600 dark:text-zinc-400">
            <Link href="/tools" className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">
              Tools
            </Link>
            <Link href="/workspace" className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">
              Workspace
            </Link>
            <Link href="/features" className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">
              Inventory
            </Link>
            <Link href="/faq" className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">
              FAQ
            </Link>
            <Link href="/privacy" className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">
              Privacy
            </Link>
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <AccountMenu />
          <Link href="/download" className="hidden sm:block">
            <Button variant="outline" size="sm">
              Mobile App
            </Button>
          </Link>
          <Link href="/workspace">
            <Button size="sm">Open Workspace</Button>
          </Link>
        </div>
      </div>
    </header>
  );
}
