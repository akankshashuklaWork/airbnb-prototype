import { Home } from "lucide-react";
import type { ReactNode } from "react";
import { AuthBackdrop } from "./AuthBackdrop";

/**
 * The centred card shared by the log-in and sign-up pages: brand mark, one h1, a short line, then the form.
 * It sits on a full-width illustrated backdrop (decorative only).
 */
export function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="relative left-1/2 -my-8 flex min-h-[calc(100dvh-5rem)] w-screen -translate-x-1/2 items-center justify-center px-4">
      <AuthBackdrop />
      <section className="relative mx-auto my-6 w-full max-w-md rounded-xl border border-line bg-surface p-6 shadow-md sm:my-12 sm:p-8">
        <span className="inline-flex size-12 items-center justify-center rounded-full bg-accent-soft text-accent">
          <Home className="size-6" aria-hidden="true" />
        </span>
        <h1 className="mt-4 text-h2 font-semibold">{title}</h1>
        <p className="mt-1 text-body text-ink-2">{subtitle}</p>
        {children}
      </section>
    </div>
  );
}
