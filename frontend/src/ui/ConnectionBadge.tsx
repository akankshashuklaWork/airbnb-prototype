import { WifiOff } from "lucide-react";
import type { ConnectionState } from "../lib/useWebSocket";

/** Hidden while live updates work; says plainly when they do not. Text, not colour alone (REQ-UI-10). */
export function ConnectionBadge({ state }: { state: ConnectionState }) {
  if (state === "open" || state === "connecting") return null;
  const text = state === "reconnecting" ? "Reconnecting…" : "Live updates unavailable";
  return (
    <span role="status" className="inline-flex min-h-9 items-center gap-1.5 rounded-full bg-surface-muted px-3 text-caption font-medium text-ink-2">
      <WifiOff className="size-4" aria-hidden="true" />
      {text}
    </span>
  );
}
