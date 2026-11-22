import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { BRAND } from "../brand";
import { EmptyState } from "../ui";

/** Placeholder landing page. The search experience replaces it with stories US-12 and US-42. */
export function Home() {
  const { session } = useAuth();
  return (
    <section className="flex flex-col items-start gap-4">
      <h1 className="text-h1 font-semibold">{BRAND.name}</h1>
      <p className="max-w-xl text-body text-ink-2">Find a place to stay, or share your own.</p>
      {session ? (
        <EmptyState title="Search is coming soon" description="Property search arrives with the next stories. You are signed in and ready." />
      ) : (
        <div className="flex flex-wrap gap-3 text-body">
          <Link className="inline-flex min-h-11 items-center rounded-md bg-accent px-5 font-medium text-white hover:bg-accent-hover" to="/register/guest">
            Sign up
          </Link>
          <Link className="inline-flex min-h-11 items-center rounded-md border border-line-input px-5 font-medium hover:bg-surface-muted" to="/login">
            Log in
          </Link>
        </div>
      )}
    </section>
  );
}

export function HostConsole() {
  return (
    <section>
      <h1 className="text-h2 font-semibold">Host console</h1>
      <EmptyState className="mt-6" title="No listings yet" description="Creating and managing listings arrives with story US-11." />
    </section>
  );
}
