import { Star, User } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { postWithDeadline } from "../booking/api";
import { ApiError, type ApiResult } from "../lib/api";
import { Button, ErrorState } from "../ui";
import { REVIEW_ERROR, REVIEW_LINK, reviewError, type Review } from "./data";
import { ReviewContent } from "./ReviewContent";
import { ReviewEditor } from "./ReviewEditor";

const PAGE_SIZE = 5;
interface Property { title: string; host_id: string }

export function PropertyReviewsPage() {
  const { propertyId = "" } = useParams();
  return <section className="mx-auto max-w-5xl"><h1 className="text-h1 font-semibold">Guest reviews</h1>
    <PropertyReviews propertyId={propertyId} />
    <Link className={`${REVIEW_LINK} mt-6`} to="/">Explore stays</Link>
  </section>;
}

export function PropertyReviews({ propertyId }: { propertyId: string }) {
  const { session, loading } = useAuth();
  if (loading) return <p role="status">Loading reviews…</p>;
  return <ReviewList key={`${propertyId}:${session?.user.role}:${session?.user.id}`} propertyId={propertyId} hostId={session?.user.role === "host" ? session.user.id : undefined} />;
}

function ReviewList({ propertyId, hostId }: { propertyId: string; hostId?: string }) {
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [propertyRetry, setPropertyRetry] = useState(0);
  const [result, setResult] = useState<ApiResult<Review[]> | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [property, setProperty] = useState<Property | null>(null);
  const [propertyError, setPropertyError] = useState<ApiError | null>(null);
  const [published, setPublished] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setPropertyError(null);
    postWithDeadline<Property>("/properties/get", { property_id: propertyId }, { signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) setProperty(data); })
      .catch(error => { if (!controller.signal.aborted) setPropertyError(reviewError(error)); });
    return () => controller.abort();
  }, [propertyId, propertyRetry]);
  useEffect(() => {
    const controller = new AbortController();
    setResult(null); setError(null); setPublished(false);
    postWithDeadline<Review[]>("/reviews/byProperty", { property_id: propertyId, page, page_size: PAGE_SIZE }, { signal: controller.signal })
      .then(value => { if (!controller.signal.aborted) setResult(value); })
      .catch(error => { if (!controller.signal.aborted) setError(reviewError(error)); });
    return () => controller.abort();
  }, [propertyId, page, retry]);
  const total = result?.page?.total ?? result?.data.length ?? 0;
  async function reply(review: Review, text: string, signal: AbortSignal) {
    try { return (await postWithDeadline<Review>("/reviews/respond", { review_id: review.review_id, response_text: text }, { signal })).data; }
    catch (error) {
      if (!(error instanceof ApiError) || error.status !== 409) throw error;
      const saved = (await postWithDeadline<Review>("/reviews/get", { review_id: review.review_id }, { signal })).data;
      if (!saved.response_text) throw new ApiError(409, "REPLY_NOT_LOADED", "A reply was already submitted, but we couldn’t load it. Please try again.");
      return saved;
    }
  }
  return <div className="@container mt-4 min-w-0">
    {property && <p className="break-words text-ink-2">{property.title}</p>}
    {hostId && propertyError && <ErrorState headingLevel={2} className={REVIEW_ERROR} title="Couldn’t verify reply access" message="You can read these reviews. Try again to check whether you can reply for this property." traceId={propertyError.traceId} onRetry={() => setPropertyRetry(n => n + 1)} />}
    <p role="status" className="mt-3 text-small text-ink-2">{published ? "Your reply is published." : ""}</p>
    {error ? <ErrorState headingLevel={2} className={REVIEW_ERROR} title="Couldn’t load guest reviews" message={error.message} traceId={error.traceId} onRetry={() => setRetry(n => n + 1)} /> : !result ? <p role="status" className="py-8 text-ink-2">Loading reviews…</p> : <>
      {result.summary && result.summary.count > 0 && <p className="mb-2 flex items-center gap-3 border-b border-line pb-6 text-h2 font-semibold tabular-nums"><Star aria-hidden="true" className="size-7 fill-ink text-ink" /><span>{result.summary.average.toFixed(2)} out of 5 · {result.summary.count} {result.summary.count === 1 ? "review" : "reviews"}</span></p>}
      {result.data.length ? <ul aria-label="Guest reviews" className="grid gap-x-16 @2xl:grid-cols-2">{result.data.map(review => <li key={review.review_id} className="min-w-0 border-b border-line py-8">
        <div className="mb-3 flex items-center gap-3"><span aria-hidden="true" className="flex size-10 items-center justify-center rounded-full bg-surface-muted text-ink-2"><User className="size-5" /></span><h2 className="text-body font-semibold">Guest review</h2></div><ReviewContent review={review} />
        {hostId && property?.host_id === hostId && !review.response_text && <ReviewEditor reply save={(text, _rating, signal) => reply(review, text, signal)} onSaved={saved => {
          setResult(current => current ? { ...current, data: current.data.map(item => item.review_id === saved.review_id ? saved : item) } : current);
          setPublished(true);
        }} />}
      </li>)}</ul> : <div className="rounded-xl border border-line px-6 py-10 text-center"><h2 className="text-h3 font-semibold">{page > 1 ? "No more reviews on this page" : "No reviews yet"}</h2><p className="mt-2 text-ink-2">{page > 1 ? "Return to the previous page to read earlier reviews." : "Guest reviews appear here after completed stays."}</p></div>}
    </>}
    {(page > 1 || total > PAGE_SIZE) && <nav aria-label="Review pages" className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5">
      <p role="status" className="text-small tabular-nums text-ink-2">Page {page}{result && ` · ${total} total`}</p>
      <div className="flex gap-2"><Button variant="secondary" disabled={page === 1} onClick={() => setPage(n => n - 1)}>Previous</Button><Button variant="secondary" disabled={!result || page * PAGE_SIZE >= total} onClick={() => setPage(n => n + 1)}>Next</Button></div>
    </nav>}
  </div>;
}
