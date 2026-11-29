import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { postWithDeadline } from "../booking/api";
import { formatDate, type Reservation } from "../booking/booking";
import { type ApiError } from "../lib/api";
import { ReviewContent } from "../reviews/ReviewContent";
import { findReservationReview, REVIEW_ERROR, REVIEW_LINK, reviewError, utcToday, type Review } from "../reviews/data";
import { ErrorState } from "../ui";

export function PastStayReview({ reservation }: { reservation: Reservation }) {
  const [label, setLabel] = useState("Stay details");
  const [review, setReview] = useState<Review | null | undefined>(undefined);
  const [error, setError] = useState<ApiError | null>(null);
  const [retry, setRetry] = useState(0);
  const trip = `/trips/${encodeURIComponent(reservation.reservation_id)}#review`;
  useEffect(() => {
    const controller = new AbortController();
    setLabel("Stay details");
    postWithDeadline<{ title: string; city?: string }>("/properties/get", { property_id: reservation.property_id }, { signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) setLabel([data.title, data.city].filter(Boolean).join(" · ")); })
      .catch(() => {});
    return () => controller.abort();
  }, [reservation.property_id]);
  useEffect(() => {
    const controller = new AbortController();
    setReview(undefined); setError(null);
    findReservationReview(reservation.property_id, reservation.reservation_id, controller.signal)
      .then(value => { if (!controller.signal.aborted) setReview(value); })
      .catch(error => { if (!controller.signal.aborted) setError(reviewError(error)); });
    return () => controller.abort();
  }, [reservation.property_id, reservation.reservation_id, retry]);
  const canReview = reservation.status === "CONFIRMED" && reservation.check_out <= utcToday();
  function renderReview() {
    if (error) return <ErrorState className={REVIEW_ERROR} title="Couldn’t load this stay’s review" message={error.message} traceId={error.traceId} onRetry={() => setRetry(n => n + 1)} />;
    if (review === undefined) return <p role="status" className="text-small text-ink-2">Loading this stay’s review…</p>;
    if (review) return <ReviewContent review={review} />;
    return <p className="text-ink-2">{canReview ? "You haven’t reviewed this stay yet." : "No review was published for this stay."}</p>;
  }
  return <li className="min-w-0 py-5">
    <h3 className="break-words font-semibold">{label}</h3>
    <p className="mt-1 text-small text-ink-2">{formatDate(reservation.check_in)} – {formatDate(reservation.check_out)}</p>
    <p className="mt-1 break-all text-caption text-ink-3">Reference: {reservation.reservation_id}</p>
    <div className="mt-4">{renderReview()}</div>
    <Link className={`${REVIEW_LINK} mt-3`} to={trip}>{review === null && canReview ? "Review this stay" : "Open trip and review"}</Link>
  </li>;
}
