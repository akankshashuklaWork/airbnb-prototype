import { useEffect, useId, useRef, useState } from "react";
import { ApiError } from "../lib/api";
import { Button } from "../ui";
import { postWithDeadline } from "./api";
import { formatDate, type Reservation } from "./booking";
import { uuid } from "../lib/uuid";

export const CANCELLATION_WINDOW_HOURS = 48;

interface Pending { key: string; reason: string }

const storageKey = (guestId: string, reservationId: string) => `airbnb-prototype.cancel.${guestId}.${reservationId}`;

export function readCancel(guestId: string, reservationId: string): Pending | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey(guestId, reservationId)) ?? "null");
    return saved && typeof saved.key === "string" && typeof saved.reason === "string" ? saved : null;
  } catch {
    return null;
  }
}

function saveCancel(guestId: string, reservationId: string, pending: Pending | null) {
  try {
    if (pending) sessionStorage.setItem(storageKey(guestId, reservationId), JSON.stringify(pending));
    else sessionStorage.removeItem(storageKey(guestId, reservationId));
  } catch {
    return;
  }
}

export function cancelDeadline(checkIn: string) {
  return new Date(Date.parse(`${checkIn}T00:00:00Z`) - CANCELLATION_WINDOW_HOURS * 3600000);
}

const deadlineText = (value: Date) => value.toLocaleString("en-US", {
  month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit", timeZone: "UTC", timeZoneName: "short",
});

export function GuestCancel({ reservation, guestId, now = () => new Date(), onCancelled }: {
  reservation: Reservation;
  guestId: string;
  now?: () => Date;
  onCancelled: () => void;
}) {
  const id = useId();
  const [pending, setPending] = useState<Pending | null>(() => readCancel(guestId, reservation.reservation_id));
  const [open, setOpen] = useState(false);
  const cancelButton = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && !open) cancelButton.current?.focus();
    wasOpen.current = open;
  }, [open]);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const confirmed = reservation.status === "CONFIRMED";
  const deadline = cancelDeadline(reservation.check_in);
  const closed = confirmed && now().getTime() > deadline.getTime();
  if (reservation.status !== "PENDING" && !confirmed && !pending) return null;

  async function send(attempt: Pending) {
    if (busy) return;
    setBusy(true);
    setError(null);
    saveCancel(guestId, reservation.reservation_id, attempt);
    setPending(attempt);
    try {
      await postWithDeadline("/bookings/cancel", {
        reservation_id: reservation.reservation_id,
        ...(attempt.reason ? { reason: attempt.reason } : {}),
      }, { idempotencyKey: attempt.key });
      saveCancel(guestId, reservation.reservation_id, null);
      setPending(null);
      setOpen(false);
      onCancelled();
    } catch (failure) {
      const problem = failure instanceof ApiError ? failure : new ApiError(0, "UNKNOWN", "Something went wrong. Please try again.");
      const retryable = problem.status === 0 || problem.status >= 500;
      if (!retryable) {
        saveCancel(guestId, reservation.reservation_id, null);
        setPending(null);
        if (problem.status === 409) onCancelled();
      }
      setError(problem);
    } finally {
      setBusy(false);
    }
  }

  return <section aria-labelledby={`${id}-title`} className="mt-2 rounded-md border border-line p-5">
    <h2 id={`${id}-title`} className="text-h3 font-semibold">Cancel this {confirmed ? "stay" : "request"}</h2>
    {pending && !busy && error === null && <p className="mt-2 text-small font-medium">Your last cancellation did not finish. Finish it to free the nights.</p>}
    {error && <div role="alert" className="mt-3 text-small">
      <p className="font-medium text-danger">{error.code === "CANCELLATION_WINDOW_CLOSED" ? `Confirmed stays can be cancelled online until ${CANCELLATION_WINDOW_HOURS} hours before check-in. Please message your host.` : error.code === "INVALID_STATE_TRANSITION" ? "This reservation changed before your cancellation arrived. Its latest status is shown above." : error.message}</p>
    </div>}
    {pending ? <Button className="mt-3" variant="danger" loading={busy} onClick={() => void send(pending)}>Finish cancelling</Button>
      : closed ? <p className="mt-2 text-small text-ink-2">Free cancellation ended on {deadlineText(deadline)}, {CANCELLATION_WINDOW_HOURS} hours before check-in on {formatDate(reservation.check_in)}. Please message your host if your plans change.</p>
      : open ? <form className="mt-3 space-y-3" onSubmit={event => { event.preventDefault(); void send({ key: uuid(), reason: reason.trim() }); }}>
        <p className="text-small text-ink-2">{confirmed ? `You can cancel until ${deadlineText(deadline)}. The nights are released for other guests.` : "The host will no longer see this request."}</p>
        <div className="flex flex-col gap-1.5">
          <label htmlFor={`${id}-reason`} className="text-small font-medium text-ink">Reason (optional)</label>
          <textarea autoFocus id={`${id}-reason`} rows={3} maxLength={500} value={reason} disabled={busy} onChange={event => setReason(event.target.value)}
            className="rounded-md border border-line-input bg-surface px-3 py-2 text-body text-ink" />
        </div>
        <div className="flex flex-wrap gap-3">
          <Button type="submit" variant="danger" loading={busy}>Yes, cancel {confirmed ? "my stay" : "my request"}</Button>
          <Button variant="secondary" disabled={busy} onClick={() => { setOpen(false); setError(null); }}>Keep it</Button>
        </div>
      </form>
      : <>
        <p className="mt-2 text-small text-ink-2">{confirmed ? `Free cancellation until ${deadlineText(deadline)}.` : "You can withdraw this request while the host has not answered."}</p>
        <Button ref={cancelButton} className="mt-3" variant="danger" onClick={() => { setOpen(true); setError(null); }}>{confirmed ? "Cancel stay" : "Cancel request"}</Button>
      </>}
  </section>;
}
