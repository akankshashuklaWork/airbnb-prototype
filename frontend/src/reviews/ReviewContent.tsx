import { Star } from "lucide-react";
import { formatDate } from "../booking/booking";
import { cn } from "../lib/cn";
import { type Review } from "./data";

export function ReviewContent({ review }: { review: Review }) {
  return <>
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <span aria-hidden="true" className="flex gap-0.5">{[1, 2, 3, 4, 5].map(star => <Star key={star} className={cn("size-3.5", star <= review.rating ? "fill-ink text-ink" : "text-line-input")} />)}</span>
      <p className="text-small font-semibold">{review.rating} out of 5</p>
      <p className="text-small text-ink-2"><time dateTime={review.created_datetime}>{formatDate(review.created_datetime)}</time></p>
    </div>
    <p className="mt-3 max-w-prose whitespace-pre-wrap break-words">{review.review_text}</p>
    {review.response_text && <div className="mt-5 rounded-xl bg-surface-muted p-4">
      <p className="font-semibold">Host reply{review.response_datetime && <time className="ml-3 text-small font-normal text-ink-2" dateTime={review.response_datetime}>{formatDate(review.response_datetime)}</time>}</p>
      <p className="mt-2 max-w-prose whitespace-pre-wrap break-words text-ink-2">{review.response_text}</p>
    </div>}
  </>;
}
