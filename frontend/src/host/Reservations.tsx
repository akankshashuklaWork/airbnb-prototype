import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { actionInFlight, definitive, performAction, readPending, type Action, type Decision } from "./actions";
import { ApiError } from "../lib/api";
import { Button, EmptyState, RESERVATION_SPECS, StatusPill, TextField, useToast, type ReservationStatus } from "../ui";
import { money, onPropertyChanged, Pagination, QueryError, shortDate, useHostQuery } from "./data";
import { uuid } from "../lib/uuid";

const PAGE_SIZE = 10;
interface Reservation {
  reservation_id: string; guest_id: string; check_in: string; check_out: string; guest_count: number;
  status: ReservationStatus; row_version: number; guest_message?: string; trace_id?: string;
  price_breakdown?: { total?: number }; // empty ({}) for a request the worker rejected, so the total may be missing
}
const labels = { approve: "Approve request", decline: "Decline request", cancel: "Cancel reservation" };
const recoveryLabels = { approve: "Approval", decline: "Decline", cancel: "Cancellation" };
const statuses = ["PENDING", "CONFIRMED", "DECLINED", "REJECTED", "CANCELLED", "EXPIRED"] as const;

export function Reservations({ propertyId }: { propertyId: string }) {
  const { session } = useAuth();
  const storageKey = `airbnb-prototype.host-action.${session!.user.id}.${propertyId}`;
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [decision, setDecision] = useState<Decision | null>(() => readPending(storageKey));
  const [busy, setBusy] = useState(actionInFlight(decision));
  const submitting = useRef(false);
  const [error, setError] = useState<ApiError | null>(null);
  // An approval refused because property-service was down changed nothing (it fails before anything is saved).
  const [notApplied, setNotApplied] = useState(false);
  const toast = useToast();
  const query = useHostQuery<Reservation[]>("/bookings/byProperty", { property_id: propertyId, ...(status ? { status: [status] } : {}), page, page_size: PAGE_SIZE }, propertyId);
  useEffect(() => onPropertyChanged(propertyId, () => {
    const saved = readPending(storageKey);
    setDecision(current => current?.attempted ? saved : current);
    setBusy(actionInFlight(saved));
  }), [propertyId, storageKey]);
  const choose = (reservation: Reservation, action: Action) => { setError(null); setNotApplied(false); setDecision({ reservation: { reservation_id: reservation.reservation_id, row_version: reservation.row_version, check_in: reservation.check_in, check_out: reservation.check_out }, action, reason: "", key: uuid(), attempted: false }); };
  const submit = async () => {
    if (!decision || submitting.current || (decision.action === "cancel" && !decision.reason.trim())) return;
    submitting.current = true;
    setBusy(true); setError(null); setNotApplied(false);
    const attempt = { ...decision, attempted: true };
    setDecision(attempt);
    try {
      await performAction(storageKey, propertyId, attempt);
      setDecision(null);
      toast.show({ title: attempt.action === "approve" ? "Reservation approved" : attempt.action === "decline" ? "Request declined" : "Reservation cancelled", tone: "success" });
    } catch (cause) {
      const failure = cause as ApiError;
      if (failure.status === 409) {
        setDecision(null);
        toast.show({ title: failure.code === "DATES_UNAVAILABLE" ? "Dates no longer available" : "Reservation has changed", description: failure.message, tone: "error" });
      } else {
        setError(failure);
        if (attempt.action === "approve" && failure.status === 503 && failure.code === "DEPENDENCY_UNAVAILABLE") setNotApplied(true);
        // A network/5xx response may hide a committed action: retain its exact body and key for retry.
        if (definitive(failure) || failure.code === "STORAGE_UNAVAILABLE") setDecision({ ...attempt, attempted: false, key: uuid() });
      }
    } finally { submitting.current = false; setBusy(false); }
  };
  return <section aria-labelledby="reservations-title" className="space-y-5">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><h2 id="reservations-title" className="text-h2 font-semibold">Reservations</h2><p className="mt-1 text-small text-ink-2">Review requests and manage approved stays.</p></div>
      <label className="flex flex-col gap-1 text-small font-medium">Status
        <select className="min-h-11 rounded-full border border-line-input bg-surface px-4 text-body" value={status} disabled={!!decision} onChange={e => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>{statuses.map(s => <option key={s} value={s}>{RESERVATION_SPECS[s].label}</option>)}
        </select>
      </label>
    </div>
          {decision && <form className="max-w-xl space-y-4 rounded-xl border border-line bg-surface p-6 shadow-md" onSubmit={e => { e.preventDefault(); void submit(); }}>
            <h3 className="font-semibold">{notApplied && !busy ? "Approval not completed" : decision.attempted && !busy ? `${recoveryLabels[decision.action]} confirmation pending` : labels[decision.action]}</h3>
            <p className="text-small">{shortDate(decision.reservation.check_in)} – {shortDate(decision.reservation.check_out)}</p>
            <p className="text-small text-ink-2">{notApplied && !busy ? "The property service is unavailable, so nothing was changed. Try again in a moment." : decision.attempted && !busy ? `We didn’t receive the result of your ${recoveryLabels[decision.action].toLowerCase()} request. It may already be complete. Check the result to continue.` : decision.action === "approve" ? "Approval reserves these nights for this guest and declines overlapping requests." : decision.action === "cancel" ? "Cancelling releases these nights. Tell the guest why you need to cancel." : "This guest’s request will be declined."}</p>
            {decision.action !== "approve" && <TextField label={decision.attempted ? (decision.action === "cancel" ? "Submitted cancellation reason" : "Submitted reason") : decision.action === "cancel" ? "Cancellation reason" : "Reason (optional)"} required={decision.action === "cancel"} maxLength={500} value={decision.reason} disabled={busy || decision.attempted} onChange={e => setDecision({ ...decision, reason: e.target.value })} />}
            {error && <div role="alert" className="text-small text-danger"><p>{error.message}</p>{error.traceId && <p className="break-all">Trace ID: {error.traceId}</p>}</div>}
            <div className="flex flex-wrap gap-3"><Button type="submit" variant={decision.action === "approve" ? "primary" : "danger"} loading={busy} disabled={decision.action === "cancel" && !decision.reason.trim()}>{notApplied && !busy ? "Try approval again" : decision.attempted && !busy ? `Check ${recoveryLabels[decision.action].toLowerCase()} result` : `Confirm ${decision.action === "approve" ? "approval" : decision.action === "decline" ? "decline" : "cancellation"}`}</Button>
              {!decision.attempted && <Button variant="secondary" onClick={() => { setDecision(null); setError(null); }}>Keep reservation</Button>}</div>
          </form>}
    {query.error ? <QueryError error={query.error} retry={query.reload} /> : !query.result ? <p role="status">Loading reservations…</p> : <>
      {query.result.data.length === 0 ? <EmptyState title="No reservations to show" description="New requests and stays will appear here. You can also try a different status." /> :
        <ul className="grid gap-4">{query.result.data.map(r => <li key={r.reservation_id} className="space-y-4 rounded-xl border border-line bg-surface p-5 shadow-sm sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3"><div>
            <h3 className="font-semibold">{shortDate(r.check_in)} – {shortDate(r.check_out)}</h3>
            <p className="mt-1 text-small text-ink-2">{r.guest_count} {r.guest_count === 1 ? "guest" : "guests"}{typeof r.price_breakdown?.total === "number" && ` · ${money(r.price_breakdown.total)} total`}</p>
            <p className="mt-1 break-all text-caption text-ink-3">Reservation {r.reservation_id}</p>
            {r.trace_id && <p className="break-all text-caption text-ink-3">Trace ID: <Link className="inline-flex min-h-11 max-w-full items-center text-accent underline" to={`/ops/trace/${encodeURIComponent(r.trace_id)}`}>{r.trace_id}</Link></p>}
          </div><StatusPill kind="reservation" status={r.status} /></div>
          {r.guest_message && <p className="max-w-prose break-words text-small text-ink-2">Guest message: {r.guest_message}</p>}
          {!decision && <div className="flex flex-wrap gap-3">{r.status === "PENDING" ? <>
            <Button onClick={() => choose(r, "approve")}>{labels.approve}</Button><Button variant="secondary" onClick={() => choose(r, "decline")}>{labels.decline}</Button>
          </> : r.status === "CONFIRMED" && <Button variant="secondary" onClick={() => choose(r, "cancel")}>{labels.cancel}</Button>}</div>}

        </li>)}</ul>}
      <Pagination page={page} size={PAGE_SIZE} total={query.result.page?.total ?? query.result.data.length} onChange={setPage} disabled={!!decision} />
    </>}
  </section>;
}
