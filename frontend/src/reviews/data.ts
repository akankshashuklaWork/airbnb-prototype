import { postWithDeadline } from "../booking/api";
import { ApiError } from "../lib/api";

export interface Review {
  review_id: string;
  reservation_id: string;
  property_id: string;
  guest_id: string;
  host_id: string;
  rating: number;
  review_text: string;
  created_datetime: string;
  response_text: string | null;
  response_datetime: string | null;
}

export const REVIEW_LINK = "inline-flex min-h-11 items-center rounded-md text-accent underline underline-offset-4 hover:text-accent-hover";
export const REVIEW_ERROR = "my-4 [&_button]:min-h-11 [&_code]:break-all [&_code]:text-ink-2";
export const utcToday = () => new Date().toISOString().slice(0, 10);
export const reviewError = (error: unknown) => error instanceof ApiError ? error : new ApiError(0, "REVIEW_UNAVAILABLE", "Reviews are temporarily unavailable. Please try again.");

/** The frozen API lists reviews by property only. Bound the entire search, not just each page. */
export async function findReservationReview(propertyId: string, reservationId: string, signal: AbortSignal): Promise<Review | null> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal.aborted) abort();
  else signal.addEventListener("abort", abort, { once: true });
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; abort(); }, 15000);
  try {
    for (let page = 1; page <= 10000; page++) {
      if (controller.signal.aborted) throw new DOMException("Aborted", "AbortError");
      const result = await postWithDeadline<Review[]>("/reviews/byProperty", { property_id: propertyId, page, page_size: 50 }, { signal: controller.signal });
      const found = result.data.find(review => review.reservation_id === reservationId);
      if (found) return found;
      if (!result.page || result.page.page * result.page.page_size >= result.page.total) return null;
    }
    throw new ApiError(0, "REVIEW_LOOKUP_LIMIT", "We couldn’t finish checking this stay’s review. Please try again.");
  } catch (error) {
    if (timedOut && !signal.aborted) throw new ApiError(0, "REQUEST_TIMEOUT", "Checking this stay’s review is taking too long. Please try again.");
    // A removed property without reviews returns 404; persisted reviews remain publicly readable.
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  } finally {
    clearTimeout(timer);
    signal.removeEventListener("abort", abort);
  }
}
