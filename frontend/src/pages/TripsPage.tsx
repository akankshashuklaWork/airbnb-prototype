import { CalendarDays, CircleCheck, Clock, Hourglass, Luggage, RefreshCw, TimerOff, Ban, Ticket, Users, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { ApiError, post } from "../lib/api";
import { gatewayUrl, useWebSocket } from "../lib/useWebSocket";
import { Button } from "../ui";
import { uuid } from "../lib/uuid";

type WaitlistEntry = {
  waitlist_id: string;
  property_id: string;
  check_in: string;
  check_out: string;
  guest_count: number;
  status: "WAITING" | "OFFERING" | "OFFERED" | "ACCEPTED" | "RELEASING" | "EXPIRED" | "LEFT";
  offer_expires_at?: string | null;
  offer_reservation_id?: string | null;
};

type WaitlistList = {
  entries: WaitlistEntry[];
  page: number;
  page_size: number;
  total: number;
};

const statusLabels: Record<WaitlistEntry["status"], string> = {
  WAITING: "Waiting for dates",
  OFFERING: "Preparing an offer",
  OFFERED: "Offer available",
  ACCEPTED: "Booking request submitted",
  RELEASING: "Updating waitlist",
  EXPIRED: "Offer expired",
  LEFT: "Left waitlist",
};

// Tone and icon per status. The label text is always shown too, so colour is never the only signal.
const statusStyle: Record<WaitlistEntry["status"], { tone: string; Icon: LucideIcon }> = {
  WAITING: { tone: "bg-info-bg text-info", Icon: Clock },
  OFFERING: { tone: "bg-neutral-bg text-neutral", Icon: Hourglass },
  OFFERED: { tone: "bg-accent-soft text-accent", Icon: Ticket },
  ACCEPTED: { tone: "bg-success-bg text-success", Icon: CircleCheck },
  RELEASING: { tone: "bg-neutral-bg text-neutral", Icon: Hourglass },
  EXPIRED: { tone: "bg-neutral-bg text-neutral", Icon: TimerOff },
  LEFT: { tone: "bg-neutral-bg text-neutral", Icon: Ban },
};

function WaitlistBadge({ status }: { status: WaitlistEntry["status"] }) {
  const { tone, Icon } = statusStyle[status];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-small font-medium ${tone}`}>
      <Icon className="size-4" aria-hidden="true" />
      {statusLabels[status]}
    </span>
  );
}

export function TripsPage() {
  const { session, loading: authLoading } = useAuth();
  const guestId = session?.user.role === "guest" ? session.user.id : null;
  const [entries, setEntries] = useState<WaitlistEntry[]>([]);
  const [pageError, setPageError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    if (!guestId) return;
    setRefreshing(true);
    try {
      const { data } = await post<WaitlistList>("/waitlist/byGuest", { page: 1, page_size: 100 });
      setEntries(data.entries);
      setPageError(null);
    } catch (error) {
      setPageError(error instanceof ApiError ? error.message : "Waitlist entries could not be loaded.");
    } finally {
      setRefreshing(false);
    }
  }, [guestId]);

  useWebSocket({
    url: session ? gatewayUrl(session.token) : null,
    channels: session ? [`user:${session.user.id}`] : [],
    onMessage: (message) => {
      if (message?.type === "waitlist.offer" || message?.type === "waitlist.expired") void load();
    },
  });

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const timer = window.setInterval(() => void load(), 10000);
    return () => window.clearInterval(timer);
  }, [load]);

  const leave = async (entry: WaitlistEntry) => {
    setBusyId(entry.waitlist_id);
    try {
      await post("/waitlist/leave", { waitlist_id: entry.waitlist_id });
      await load();
    } catch (error) {
      const message = error instanceof ApiError ? error.message : "The waitlist entry could not be left.";
      setPageError(message);
    } finally {
      setBusyId(null);
    }
  };

  const accept = async (entry: WaitlistEntry) => {
    setBusyId(entry.waitlist_id);
    try {
      await post(
        "/waitlist/accept",
        { waitlist_id: entry.waitlist_id },
        { idempotencyKey: uuid() },
      );
      await load();
    } catch (error) {
      await load();
      setPageError(error instanceof ApiError ? error.message : "The waitlist offer could not be accepted.");
    } finally {
      setBusyId(null);
    }
  };

  if (authLoading) {
    return <p role="status">Loading your trips...</p>;
  }

  if (!session || session.user.role !== "guest") {
    return <p role="alert">Sign in with a guest account to view your waitlists.</p>;
  }

  return (
    <section aria-labelledby="trips-title" className="mx-auto w-full max-w-4xl py-6 sm:py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 id="trips-title" className="text-h1 font-semibold">Trips and waitlists</h1>
          <p className="mt-2 text-body text-ink-2">Offers for cancelled dates appear here and are held for 15 minutes.</p>
          <p className="mt-1 text-small text-ink-2">
            Looking for your bookings?{" "}
            <Link className="text-accent underline underline-offset-4" to="/dashboard">See your dashboard</Link>.
          </p>
        </div>
        <Button type="button" variant="secondary" onClick={() => void load()} disabled={refreshing}>
          <span className="inline-flex items-center gap-2">
            <RefreshCw className={`size-4 ${refreshing ? "animate-spin motion-reduce:animate-none" : ""}`} aria-hidden="true" />
            {refreshing ? "Refreshing..." : "Refresh"}
          </span>
        </Button>
      </header>

      {pageError && <p role="alert" className="mb-4 rounded-xl border border-danger bg-danger-bg/40 p-4 text-small font-medium text-danger">{pageError}</p>}

      {entries.length === 0 ? (
        <section aria-labelledby="waitlist-empty-title" className="flex flex-col items-center gap-3 rounded-xl border border-line px-6 py-12 text-center shadow-sm">
          <span className="inline-flex size-12 items-center justify-center rounded-full bg-accent-soft text-accent"><Luggage className="size-6" aria-hidden="true" /></span>
          <h2 id="waitlist-empty-title" className="text-h3 font-semibold">No waitlists yet</h2>
          <p className="max-w-md text-body text-ink-2">When unavailable dates become available, you can join their waitlist from a property page.</p>
          <Link className="inline-flex min-h-11 items-center rounded-md bg-accent px-5 text-body font-medium text-white hover:bg-accent-hover" to="/">Explore stays</Link>
        </section>
      ) : (
        <ul className="space-y-4">
          {entries.map((entry) => (
            <li key={entry.waitlist_id} className="rounded-xl border border-line bg-surface p-5 shadow-sm transition-shadow duration-150 hover:shadow-md sm:p-6">
              <article aria-labelledby={`waitlist-${entry.waitlist_id}`}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <h2 id={`waitlist-${entry.waitlist_id}`} className="text-h3 font-semibold">
                    <Link className="underline underline-offset-4" to={`/property/${entry.property_id}`}>
                      Property {entry.property_id}
                    </Link>
                  </h2>
                  <WaitlistBadge status={entry.status} />
                </div>
                <dl className="mt-4 grid grid-cols-2 gap-4 text-small sm:grid-cols-3">
                  <div>
                    <dt className="flex items-center gap-1.5 text-ink-3"><CalendarDays className="size-4" aria-hidden="true" />Check-in</dt>
                    <dd className="mt-1 text-body font-medium">{entry.check_in}</dd>
                  </div>
                  <div>
                    <dt className="flex items-center gap-1.5 text-ink-3"><CalendarDays className="size-4" aria-hidden="true" />Check-out</dt>
                    <dd className="mt-1 text-body font-medium">{entry.check_out}</dd>
                  </div>
                  <div>
                    <dt className="flex items-center gap-1.5 text-ink-3"><Users className="size-4" aria-hidden="true" />Guests</dt>
                    <dd className="mt-1 text-body font-medium">{entry.guest_count}</dd>
                  </div>
                </dl>
                {entry.status === "OFFERED" && (
                  <p role="status" className="mt-4 rounded-xl bg-accent-soft p-4 text-small text-ink">
                    Offer expires {entry.offer_expires_at ? new Date(entry.offer_expires_at).toLocaleString() : "soon"}.
                    Accepting starts a normal booking request and does not bypass host approval.
                  </p>
                )}
                {entry.status === "ACCEPTED" && entry.offer_reservation_id && (
                  <p role="status" className="mt-4 text-small text-ink-2">
                    Booking request submitted. <Link className="text-accent underline underline-offset-4" to={`/trips/${entry.offer_reservation_id}`}>View booking status</Link>.
                  </p>
                )}
                <div className="mt-4 flex flex-wrap gap-3">
                  {entry.status === "OFFERED" && (
                    <Button type="button" disabled={busyId === entry.waitlist_id} onClick={() => void accept(entry)}>
                      {busyId === entry.waitlist_id ? "Accepting..." : "Accept offer"}
                    </Button>
                  )}
                  {["WAITING", "OFFERING", "OFFERED", "RELEASING"].includes(entry.status) && (
                    <Button type="button" variant="secondary" disabled={busyId === entry.waitlist_id} onClick={() => void leave(entry)}>
                      {busyId === entry.waitlist_id ? "Updating..." : "Leave waitlist"}
                    </Button>
                  )}
                </div>
              </article>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
