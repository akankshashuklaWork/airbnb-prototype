import { CircleAlert, SearchX } from "lucide-react";
import { useState, type ReactNode } from "react";
import { cn } from "../lib/cn";
import { Button } from "./Button";

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn("animate-pulse rounded-md bg-surface-muted", className)} />;
}

/** Placeholder with the same shape as PropertyCard, shown while results load. */
export function PropertyCardSkeleton() {
  return (
    <div role="status" aria-label="Loading property" className="flex flex-col gap-3">
      <Skeleton className="aspect-[4/3] w-full rounded-lg" />
      <Skeleton className="h-4 w-2/3" />
      <Skeleton className="h-4 w-1/2" />
      <Skeleton className="h-4 w-1/3" />
      <span className="sr-only">Loading</span>
    </div>
  );
}

export function EmptyState({ title, description, action, className, headingLevel = 3 }: { title: string; description?: string; action?: ReactNode; className?: string; headingLevel?: 2 | 3 }) {
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <section className={cn("flex flex-col items-center gap-3 rounded-lg border border-line px-6 py-12 text-center", className)}>
      <SearchX className="size-10 text-ink-3" aria-hidden="true" />
      <Heading className="text-h3 font-semibold">{title}</Heading>
      {description && <p className="max-w-md text-body text-ink-2">{description}</p>}
      {action}
    </section>
  );
}

export function ErrorState({
  title = "Something went wrong",
  message,
  traceId,
  onRetry,
  className,
  headingLevel = 3,
}: {
  title?: string;
  message: string;
  /** Shown so the problem can be found in the trace explorer (docs/kafka-event-contracts.md 7). */
  traceId?: string;
  onRetry?: () => void;
  className?: string;
  headingLevel?: 2 | 3;
}) {
  const Heading = headingLevel === 2 ? "h2" : "h3";
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(traceId ?? "");
      setCopied(true);
    } catch {
      setCopied(false); // clipboard may be unavailable; the id stays visible and selectable
    }
  };
  return (
    <section role="alert" className={cn("flex flex-col items-center gap-3 rounded-lg border border-danger-bg bg-danger-bg/40 px-6 py-12 text-center", className)}>
      <CircleAlert className="size-10 text-danger" aria-hidden="true" />
      <Heading className="text-h3 font-semibold">{title}</Heading>
      <p className="max-w-md text-body text-ink-2">{message}</p>
      <div className="flex flex-wrap items-center justify-center gap-3">
        {onRetry && <Button onClick={onRetry}>Try again</Button>}
        {traceId && (
          <Button variant="secondary" size="sm" onClick={copy}>
            {copied ? "Copied" : "Copy trace ID"}
          </Button>
        )}
      </div>
      {traceId && <code className="text-caption text-ink-2">{traceId}</code>}
    </section>
  );
}
