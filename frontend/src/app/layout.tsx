import type { ReactNode } from "react";
import Link from "next/link";
import "./globals.css";
import { Providers } from "./providers";
import { SearchBox } from "@/components/search-box";

const DEMO_MODE = process.env.NEXT_PUBLIC_DEMO_MODE === "true";

export const metadata = {
  title: "Football Intelligence",
  description: "Football analytics: fixtures, form, and probabilistic match insights.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans">
        <Providers>
          <a
            href="#main"
            className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-surface-2 focus:px-3 focus:py-2 focus:text-sm"
          >
            Skip to main content
          </a>
          <header className="border-b border-line bg-surface">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2 sm:h-14 sm:flex-nowrap sm:py-0">
              <Link
                href="/"
                className="flex items-center gap-2 text-sm font-semibold tracking-tight"
              >
                <span aria-hidden="true" className="inline-block h-2.5 w-2.5 rounded-sm bg-accent" />
                Football Intelligence
              </Link>
              <nav aria-label="Main" className="order-3 flex w-full items-center gap-1 border-t border-line/60 pt-1.5 sm:order-none sm:ml-2 sm:w-auto sm:border-0 sm:pt-0">
                <Link
                  href="/"
                  className="rounded px-2.5 py-1 text-sm text-foreground hover:bg-surface-2"
                >
                  Dashboard
                </Link>
                <Link
                  href="/compare/teams"
                  className="rounded px-2.5 py-1 text-sm text-foreground hover:bg-surface-2"
                >
                  Compare
                </Link>
                <Link
                  href="/search"
                  className="rounded px-2.5 py-1 text-sm text-foreground hover:bg-surface-2"
                >
                  Search
                </Link>
              </nav>
              <div className="ml-auto flex items-center gap-3">
                <SearchBox />
                {DEMO_MODE ? (
                  <span
                    className="rounded border border-line bg-surface-2 px-2 py-0.5 text-xs font-medium text-warning"
                    title="Serving the built-in demo dataset (no live API calls)"
                  >
                    DEMO
                  </span>
                ) : null}
              </div>
            </div>
          </header>
          <main id="main" className="mx-auto max-w-6xl px-4 pb-16 pt-6">
            {children}
          </main>
        </Providers>
      </body>
    </html>
  );
}
