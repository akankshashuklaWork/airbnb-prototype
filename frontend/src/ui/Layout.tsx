import { Home } from "lucide-react";
import type { ReactNode } from "react";
import { BRAND } from "../brand";

/** First focusable element: lets keyboard users jump past the header (REQ-UI-10). */
export function SkipLink() {
  return (
    <a
      href="#content"
      className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-surface focus:px-4 focus:py-2 focus:shadow-md"
    >
      Skip to main content
    </a>
  );
}

/** Sticky header: brand, the search in the middle (large screens) and the links on the right. */
export function Header({ children, search }: { children?: ReactNode; search?: ReactNode }) {
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-x-4 px-4 md:px-6 lg:h-20 lg:px-10">
        <a href="/" className="inline-flex min-h-11 items-center gap-2 text-h3 font-semibold text-accent">
          <Home className="size-6" aria-hidden="true" />
          <span>{BRAND.name}</span>
        </a>
        {search && <div>{search}</div>}
        <nav aria-label="Main">
          <ul className="flex items-center gap-4 text-small font-medium">
            <li className="hidden xl:block">
              <a href="/design" className="inline-flex min-h-11 items-center whitespace-nowrap rounded-md px-3 hover:bg-surface-muted">
                Design system
              </a>
            </li>
            {children}
          </ul>
        </nav>
      </div>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="mt-16 border-t border-line">
      <div className="mx-auto max-w-7xl px-4 py-8 text-small text-ink-2 md:px-6 lg:px-10">
        <p>{BRAND.disclaimer}</p>
      </div>
    </footer>
  );
}
