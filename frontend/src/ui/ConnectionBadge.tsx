import { WifiOff } from "lucide-react";
import type { ConnectionState } from "../lib/useWebSocket";

/** Hidden while live updates work; says plainly when they do not. Text, not colour alone (REQ-UI-10). */
export function ConnectionBadge({ state }: { state: ConnectionState }) {
  if (state === "open" || state === "connecting") return null;
  const text = state === "reconnecting" ? "Reconnecting…" : "Live updates unavailable";
  return (
    <span role="status" className="inline-flex min-h-9 items-center gap-1.5 rounded-full bg-surface-muted px-2.5 text-caption sm:px-3 font-medium text-ink-2">
      <WifiOff className="size-4" aria-hidden="true" />
      {/* words stay for screen readers on phones; the icon alone saves header room there */}
      <span className="sr-only sm:not-sr-only">{text}</span>
    </span>
  );
}
