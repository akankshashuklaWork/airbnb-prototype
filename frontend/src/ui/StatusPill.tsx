import { Ban, CalendarX, Check, Clock, ClockAlert, Loader2, X, type LucideIcon } from "lucide-react";
import { cn } from "../lib/cn";

/** Backend reservation values (docs/database-design.md 4.1). They are NEVER shown to users as-is. */
export type ReservationStatus = "PROCESSING" | "PENDING" | "CONFIRMED" | "DECLINED" | "REJECTED" | "CANCELLED" | "EXPIRED";
/** Agent states used by the live debate view (docs/ui-spec.md 8.1). */
export type AgentStatus = "WAITING" | "PROCESSING" | "COMPLETED" | "TIMED_OUT" | "FAILED";

type Tone = "neutral" | "info" | "success" | "warning" | "danger";
interface Spec { label: string; tone: Tone; Icon: LucideIcon; spin?: boolean; helper?: string }

const TONES: Record<Tone, string> = {
  neutral: "bg-neutral-bg text-neutral",
  info: "bg-info-bg text-info",
  success: "bg-success-bg text-success",
  warning: "bg-warning-bg text-warning",
  danger: "bg-danger-bg text-danger",
};

export const RESERVATION_SPECS: Record<ReservationStatus, Spec> = {
  PROCESSING: { label: "Sending request", tone: "neutral", Icon: Loader2, spin: true, helper: "We're checking availability" },
  PENDING: { label: "Requested", tone: "info", Icon: Clock, helper: "Waiting for the host" },
  CONFIRMED: { label: "Approved", tone: "success", Icon: Check, helper: "Your stay is confirmed" },
  DECLINED: { label: "Declined", tone: "danger", Icon: X, helper: "The host couldn't accept this request" },
  REJECTED: { label: "Unavailable", tone: "warning", Icon: CalendarX, helper: "Those dates aren't available" },
  CANCELLED: { label: "Cancelled", tone: "neutral", Icon: Ban },
  EXPIRED: { label: "Expired", tone: "neutral", Icon: ClockAlert },
};

export const AGENT_SPECS: Record<AgentStatus, Spec> = {
  WAITING: { label: "Waiting", tone: "neutral", Icon: Clock },
  PROCESSING: { label: "Processing", tone: "info", Icon: Loader2, spin: true },
  COMPLETED: { label: "Completed", tone: "success", Icon: Check },
  TIMED_OUT: { label: "Timed out", tone: "warning", Icon: ClockAlert },
  FAILED: { label: "Failed", tone: "danger", Icon: X },
};

/** Friendly text for booking.rejected reason codes (docs/kafka-event-contracts.md 3.1). */
export const REJECTION_MESSAGES: Record<string, string> = {
  DATES_UNAVAILABLE: "These dates just got booked",
  PROPERTY_NOT_FOUND: "This listing is no longer available",
  PROPERTY_INACTIVE: "This listing isn't accepting bookings right now",
  CAPACITY_EXCEEDED: "This place can't fit that many guests",
  DUPLICATE_REQUEST: "You already have a request for these dates",
  INVALID_AI_APPROVAL: "The recommendation needs your approval first",
};

export function rejectionMessage(code: string): string {
  return REJECTION_MESSAGES[code] ?? "We couldn't book these dates";
}

type PillProps =
  | { kind: "reservation"; status: ReservationStatus; showHelper?: boolean; className?: string }
  | { kind: "agent"; status: AgentStatus; showHelper?: boolean; className?: string };

/** Icon + text status pill. Colour is never the only signal. */
export function StatusPill(props: PillProps) {
  const spec = props.kind === "reservation" ? RESERVATION_SPECS[props.status] : AGENT_SPECS[props.status];
  const { Icon } = spec;
  return (
    <span className={cn("inline-flex flex-col items-start gap-0.5", props.className)} data-status={props.status}>
      <span className={cn("inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-small font-medium", TONES[spec.tone])}>
        <Icon className={cn("size-4", spec.spin && "animate-spin")} aria-hidden="true" />
        {spec.label}
      </span>
      {props.showHelper && spec.helper && <span className="text-caption text-ink-3">{spec.helper}</span>}
    </span>
  );
}
