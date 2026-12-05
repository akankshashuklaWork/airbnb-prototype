import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useLive } from "../auth/useLive";
import { ApiError } from "../lib/api";
import { Button, ErrorState, StatusPill } from "../ui";
import { rejectionMessage, type ReservationStatus } from "../ui/StatusPill";
import { formatDate, outcomeNote, readAttempt, saveAttempt, type Price, type Reservation } from "./booking";
import { PriceBreakdown } from "./PriceSummary";
import { postWithDeadline } from "./api";
import { GuestCancel, readCancel } from "./GuestCancel";
import { ReviewPanel } from "../reviews/ReviewPanel";
import { utcToday } from "../reviews/data";

const COPY: Record<ReservationStatus, [string, string]> = {
  PROCESSING: ["Checking your request", "We’re checking availability and the final price. This usually takes a few moments."],
  PENDING: ["Waiting for your host", "Your request has been sent. Your stay will be confirmed when the host approves it."],
  CONFIRMED: ["Your stay is confirmed", "Your host approved the request. You’re all set for your trip."],
  REJECTED: ["This stay couldn’t be booked", "Try different dates or explore another stay."],
  DECLINED: ["The host couldn’t accept this trip", "You can explore other stays or plan another trip."],
  CANCELLED: ["This reservation was cancelled", "You can explore other stays when you’re ready."],
  EXPIRED: ["This request expired", "Plan another stay to send a new request."],
};

function hasCompletePrice(price: Partial<Price> | undefined): price is Price {
  return !!price && [price.nights, price.nightly_price, price.subtotal, price.cleaning_fee, price.service_fee, price.total].every(Number.isFinite) && typeof price.currency === "string";
}

export function BookingStatusPage() {
  const { reservationId = "" } = useParams();
  const { session } = useAuth();
  return <ReservationView key={`${session?.user.id}:${reservationId}`} reservationId={reservationId} />;
}

function ReservationView({ reservationId }: { reservationId: string }) {
  const { session } = useAuth();
  const navigate = useNavigate();
  const [reservation, setReservation] = useState<Reservation | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [retry, setRetry] = useState(0);
  // US-23: the gateway says "this reservation changed" the moment the worker or the host decides; the page then re-reads
  // it over REST (the push is a hint, never the answer). Polling stays as the fallback if the socket is down.
  useLive(
    session ? [`user:${session.user.id}`] : [],
    frame => { if (frame?.type === "booking.status" && frame.data?.reservation_id === reservationId) setRetry(n => n + 1); },
    () => setRetry(n => n + 1),
  );
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let missing = 0;
    setError(null);
    async function refresh() {
      try {
        const { data } = await postWithDeadline<Reservation>("/bookings/get", { reservation_id: reservationId }, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setReservation(data); missing = 0;
        if (data.status === "PENDING" || data.status === "PROCESSING") timer = setTimeout(refresh, data.status === "PENDING" ? 5000 : 1000);
      } catch (e) {
        if (controller.signal.aborted) return;
        const failure = e as ApiError;
        if (failure.status === 404 && ++missing < 30) timer = setTimeout(refresh, 1000);
        else setError(failure.status === 404 ? new ApiError(404, failure.code, "We can’t find this request yet. Keep this page and try again shortly, or check the reservation link.", failure.traceId) : failure);
      }
    }
    void refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [reservationId, retry]);
  const status = reservation?.status ?? "PROCESSING";
  // An instant-book listing is confirmed by the worker itself: its first history row is CONFIRMED with reason INSTANT_BOOK.
  const instant = reservation?.history?.some(item => item.to_status === "CONFIRMED" && item.reason === "INSTANT_BOOK");
  const completed = reservation?.status === "CONFIRMED" && reservation.check_out <= utcToday();
  const [title, description] = completed ? ["Your stay is complete", "Keep your trip details here and share your experience with other guests."] : status === "CONFIRMED" && instant ? [COPY.CONFIRMED[0], "This stay confirms right away, so no host approval was needed. You’re all set for your trip."] : COPY[status];
  const reason = reservation?.history?.slice().reverse().find(item => item.to_status === "REJECTED")?.reason;
  const price = reservation?.price_breakdown;
  const note = reservation ? outcomeNote(reservation) : null;
  function anotherStay() {
    const propertyId = reservation!.property_id;
    if (readAttempt(session!.user.id, propertyId)?.reservationId === reservationId) saveAttempt(session!.user.id, propertyId, null);
    navigate(`/book/${encodeURIComponent(propertyId)}`);
  }
  return <section className="mx-auto max-w-3xl">
    <div aria-live="polite" aria-atomic="true" className="border-b border-line pb-8">
      <div key={status} className="booking-status-change"><StatusPill kind="reservation" status={status} />
        <h1 className="mt-5 text-h1 font-semibold">{title}</h1>
        {status === "REJECTED" && reason && <p className="mt-3 font-medium">{rejectionMessage(reason)}</p>}
        {note && <p className="mt-3 font-medium">{note}</p>}
        <p className="mt-3 max-w-xl text-ink-2">{description}</p>
      </div>
    </div>
    {error && <ErrorState className="mt-6" title="Status is temporarily unavailable" message={error.message} traceId={error.traceId} onRetry={() => setRetry(n => n + 1)} />}
    {reservation && <div className="grid gap-8 py-8 sm:grid-cols-2">
      <div><h2 className="text-h3 font-semibold">Your trip</h2><dl className="mt-4 space-y-4">
        <div><dt className="text-small text-ink-2">Check-in</dt><dd className="mt-1">{formatDate(reservation.check_in)}</dd></div>
        <div><dt className="text-small text-ink-2">Check-out</dt><dd className="mt-1">{formatDate(reservation.check_out)}</dd></div>
        <div><dt className="text-small text-ink-2">Guests</dt><dd className="mt-1">{reservation.guest_count}</dd></div>
        {reservation.guest_message && <div><dt className="text-small text-ink-2">Your message</dt><dd className="mt-1 whitespace-pre-wrap break-words">{reservation.guest_message}</dd></div>}
      </dl></div>
      {hasCompletePrice(price) && <div><h2 className="mb-4 text-h3 font-semibold">Final price</h2><PriceBreakdown price={price} /></div>}
    </div>}
    {reservation && session?.user.role === "guest" && (((reservation.status === "PENDING" || reservation.status === "CONFIRMED") && reservation.check_in > utcToday()) || readCancel(session.user.id, reservationId))
      && <GuestCancel reservation={reservation} guestId={session.user.id} onCancelled={() => setRetry(n => n + 1)} />}
    {reservation && (reservation.status === "CONFIRMED" || reservation.status === "CANCELLED") && reservation.check_out <= utcToday() && <ReviewPanel reservation={reservation} />}
    <div className="my-6 space-y-1 break-all text-small text-ink-2">
      <p>Reservation reference: {reservationId}</p>
      {reservation?.trace_id && <p>Trace ID: <Link className="inline-flex min-h-11 max-w-full items-center text-accent underline" to={`/ops/trace/${encodeURIComponent(reservation.trace_id)}`}>{reservation.trace_id}</Link></p>}
    </div>
    <div className="flex flex-wrap items-center gap-3">
      {!error && <Button variant="secondary" onClick={() => setRetry(n => n + 1)}>Refresh status</Button>}
      {reservation && <Button variant="secondary" onClick={anotherStay}>Plan another stay</Button>}
      <Link className="inline-flex min-h-11 items-center px-3 text-accent underline" to="/">Explore stays</Link>
    </div>
  </section>;
}
