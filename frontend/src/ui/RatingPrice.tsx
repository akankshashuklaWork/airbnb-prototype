import { Star } from "lucide-react";
import { cn } from "../lib/cn";

export function Rating({ value, count, className }: { value: number; count?: number; className?: string }) {
  const hasReviews = (count ?? 0) > 0 && value > 0;
  const text = hasReviews
    ? `Rated ${value.toFixed(1)} out of 5 from ${count} ${count === 1 ? "review" : "reviews"}`
    : "New listing, no reviews yet";
  return (
    <span className={cn("inline-flex items-center gap-1 text-small", className)} role="img" aria-label={text}>
      <Star className="size-3.5 fill-ink text-ink" aria-hidden="true" />
      {hasReviews ? (
        <>
          <span className="font-medium">{value.toFixed(1)}</span>
          {count !== undefined && <span className="text-ink-3">({count})</span>}
        </>
      ) : (
        <span className="font-medium">New</span>
      )}
    </span>
  );
}

const USD = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const USD_CENTS = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2 });

export function formatUsd(amount: number): string {
  return Number.isInteger(amount) ? USD.format(amount) : USD_CENTS.format(amount);
}

export function Price({ amount, unit = "night", className }: { amount: number; unit?: string; className?: string }) {
  return (
    <span className={cn("text-body", className)}>
      <strong className="font-semibold">{formatUsd(amount)}</strong> <span className="text-ink-2">{unit}</span>
    </span>
  );
}
