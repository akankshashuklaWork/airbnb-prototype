import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { ApiError, post } from "../lib/api";
import { gatewayUrl, useWebSocket } from "../lib/useWebSocket";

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
        { idempotencyKey: window.crypto.randomUUID() },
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
    <section aria-labelledby="trips-title" className="mx-auto w-full max-w-4xl px-4 py-8">
      <header className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 id="trips-title" className="text-heading-1">Trips and waitlists</h1>
          <p className="mt-2 text-ink-2">Offers for cancelled dates appear here and are held for 15 minutes.</p>
        </div>
        <button type="button" className="text-button" onClick={() => void load()} disabled={refreshing}>
          {refreshing ? "Refreshing..." : "Refresh"}
        </button>
      </header>

      {pageError && <p role="alert" className="mb-4 text-danger">{pageError}</p>}

      {entries.length === 0 ? (
        <section aria-labelledby="waitlist-empty-title" className="rounded-xl border border-line p-6">
          <h2 id="waitlist-empty-title" className="text-heading-2">No waitlists yet</h2>
          <p className="mt-2 text-ink-2">When unavailable dates become available, you can join their waitlist from a property page.</p>
        </section>
      ) : (
        <ul className="space-y-4">
          {entries.map((entry) => (
            <li key={entry.waitlist_id} className="rounded-xl border border-line bg-surface p-5">
              <article aria-labelledby={`waitlist-${entry.waitlist_id}`}>
                <h2 id={`waitlist-${entry.waitlist_id}`} className="text-heading-2">
                  <Link className="underline" to={`/property/${entry.property_id}`}>
                    Property {entry.property_id}
                  </Link>
                </h2>
                <dl className="mt-3 grid grid-cols-2 gap-3 text-small">
                  <div><dt className="text-ink-3">Check-in</dt><dd>{entry.check_in}</dd></div>
                  <div><dt className="text-ink-3">Check-out</dt><dd>{entry.check_out}</dd></div>
                  <div><dt className="text-ink-3">Guests</dt><dd>{entry.guest_count}</dd></div>
                  <div><dt className="text-ink-3">Status</dt><dd>{statusLabels[entry.status]}</dd></div>
                </dl>
                {entry.status === "OFFERED" && (
                  <p role="status" className="mt-3">
                    Offer expires {entry.offer_expires_at ? new Date(entry.offer_expires_at).toLocaleString() : "soon"}.
                    Accepting starts a normal booking request and does not bypass host approval.
                  </p>
                )}
                {entry.status === "ACCEPTED" && entry.offer_reservation_id && (
                  <p role="status" className="mt-3">
                    Booking request submitted. <Link className="underline" to={`/trips/${entry.offer_reservation_id}`}>View booking status</Link>.
                  </p>
                )}
                <div className="mt-4 flex flex-wrap gap-3">
                  {entry.status === "OFFERED" && (
                    <button
                      type="button"
                      className="rounded-md bg-primary px-4 py-2 text-white disabled:opacity-50"
                      disabled={busyId === entry.waitlist_id}
                      onClick={() => void accept(entry)}
                    >
                      {busyId === entry.waitlist_id ? "Accepting..." : "Accept offer"}
                    </button>
                  )}
                  {["WAITING", "OFFERING", "OFFERED", "RELEASING"].includes(entry.status) && (
                    <button
                      type="button"
                      className="rounded-md border border-line px-4 py-2 disabled:opacity-50"
                      disabled={busyId === entry.waitlist_id}
                      onClick={() => void leave(entry)}
                    >
                      {busyId === entry.waitlist_id ? "Updating..." : "Leave waitlist"}
                    </button>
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
