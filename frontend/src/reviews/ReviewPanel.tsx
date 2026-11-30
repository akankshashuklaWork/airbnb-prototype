import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { formatDate, type Reservation } from "../booking/booking";
import { postWithDeadline } from "../booking/api";
import { ApiError } from "../lib/api";
import { ErrorState } from "../ui";
import { findReservationReview, REVIEW_ERROR, REVIEW_LINK, reviewError, utcToday, type Review } from "./data";
import { ReviewContent } from "./ReviewContent";
import { ReviewEditor } from "./ReviewEditor";

export function ReviewPanel({ reservation }: { reservation: Reservation }) {
  const { session, loading } = useAuth();
  if (loading || session?.user.role !== "guest" || session.user.id !== reservation.guest_id) return null;
  return <TripReview key={`${session.user.id}:${reservation.reservation_id}:${reservation.property_id}`} reservation={reservation} />;
}

function TripReview({ reservation }: { reservation: Reservation }) {
  const { hash } = useLocation();
  const heading = useRef<HTMLHeadingElement>(null);
  const [review, setReview] = useState<Review | null | undefined>(undefined);
  const [error, setError] = useState<ApiError | null>(null);
  const [retry, setRetry] = useState(0);
  const [published, setPublished] = useState(false);
  useEffect(() => {
    if (hash === "#review") {
      heading.current?.focus();
      heading.current?.scrollIntoView?.({ block: "start" });
    }
  }, [hash]);
  useEffect(() => {
    const controller = new AbortController();
    setError(null); setReview(undefined);
    findReservationReview(reservation.property_id, reservation.reservation_id, controller.signal)
      .then(value => { if (!controller.signal.aborted) setReview(value); })
      .catch(error => { if (!controller.signal.aborted) setError(reviewError(error)); });
    return () => controller.abort();
  }, [reservation.property_id, reservation.reservation_id, retry]);

  async function save(text: string, rating: number, signal: AbortSignal) {
    try {
      return (await postWithDeadline<Review>("/reviews/create", { reservation_id: reservation.reservation_id, rating, review_text: text }, { signal })).data;
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 409) throw error;
      const saved = await findReservationReview(reservation.property_id, reservation.reservation_id, signal);
      if (!saved) throw new ApiError(409, "REVIEW_NOT_LOADED", "A review was already submitted, but we couldn’t load it. Please try again.");
      return saved;
    }
  }
  return <section id="review" aria-labelledby="trip-review-heading" className="my-8 scroll-mt-24 rounded-xl border border-line bg-surface p-6 shadow-sm sm:p-8">
    <h2 ref={heading} id="trip-review-heading" tabIndex={-1} className="text-h2 font-semibold">Your review</h2>
    <p className="mt-2 text-ink-2">For your stay from {formatDate(reservation.check_in)} to {formatDate(reservation.check_out)}.</p>
    <p role="status" className="mt-3 text-small text-ink-2">{published ? "Your review is published." : ""}</p>
    {error ? <ErrorState className={REVIEW_ERROR} title="Couldn’t load your review" message={error.message} traceId={error.traceId} onRetry={() => setRetry(n => n + 1)} /> : review === undefined ? <p role="status" className="mt-4 text-ink-2">Loading your review…</p> : review ? <div className="mt-5"><ReviewContent review={review} /></div> : reservation.status !== "CONFIRMED" ? <p className="mt-4 text-ink-2">Only confirmed stays can receive a new review after check-out.</p> : reservation.check_out > utcToday() ? <p className="mt-4 text-ink-2">After check-out, you can share a review of this stay.</p> : <ReviewEditor save={save} onSaved={value => { setReview(value); setPublished(true); }} />}
    <Link to={`/property/${encodeURIComponent(reservation.property_id)}/reviews`} className={`${REVIEW_LINK} mt-4`}>Read all guest reviews</Link>
  </section>;
}
