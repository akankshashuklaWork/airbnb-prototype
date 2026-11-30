import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { type ApiError } from "../lib/api";
import { Button, ErrorState } from "../ui";
import { REVIEW_ERROR, reviewError, type Review } from "./data";

export function ReviewEditor({ reply = false, save, onSaved }: {
  reply?: boolean;
  save: (text: string, rating: number, signal: AbortSignal) => Promise<Review>;
  onSaved: (review: Review) => void;
}) {
  const id = useId();
  const [text, setText] = useState("");
  const [rating, setRating] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const [validation, setValidation] = useState<{ field: "rating" | "text"; message: string } | null>(null);
  const [sending, setSending] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  const limit = reply ? 2000 : 4000;
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (request.current) return;
    const problem = !reply && !rating
      ? { field: "rating" as const, message: "Choose a rating from 1 to 5." }
      : !text.trim()
        ? { field: "text" as const, message: `Write your ${reply ? "reply" : "review"} before publishing.` }
        : text.length > limit
          ? { field: "text" as const, message: `Use ${limit.toLocaleString("en-US")} characters or fewer.` }
          : null;
    setValidation(problem);
    if (problem) return;
    const controller = new AbortController();
    request.current = controller;
    setSending(true); setError(null);
    try {
      const saved = await save(text.trim(), Number(rating), controller.signal);
      if (!controller.signal.aborted) onSaved(saved);
    } catch (error) {
      if (!controller.signal.aborted) setError(reviewError(error));
    } finally {
      request.current = null;
      if (!controller.signal.aborted) setSending(false);
    }
  }
  return <form onSubmit={submit} noValidate className="mt-5 space-y-4">
    {!reply && <div><label htmlFor={`${id}-rating`} className="text-small font-medium">Rating</label>
      <select id={`${id}-rating`} required disabled={sending} aria-invalid={validation?.field === "rating" || undefined} aria-describedby={validation?.field === "rating" ? `${id}-error` : undefined} className="mt-2 block min-h-11 w-full rounded-xl border border-line-input bg-surface px-3 sm:w-64" value={rating} onChange={e => { setRating(e.target.value); if (validation?.field === "rating") setValidation(null); }}>
        <option value="">Choose a rating</option>{[1, 2, 3, 4, 5].map(value => <option key={value} value={value}>{value} {value === 1 ? "star" : "stars"} out of 5</option>)}
      </select>
    </div>}
    <div><label htmlFor={`${id}-text`} className="text-small font-medium">{reply ? "Your reply" : "Your review"}</label>
      <textarea id={`${id}-text`} required disabled={sending} maxLength={limit} aria-invalid={validation?.field === "text" || undefined} aria-describedby={`${id}-hint ${id}-limit${validation?.field === "text" ? ` ${id}-error` : ""}`} className="mt-2 min-h-36 w-full resize-y rounded-xl border border-line-input bg-surface p-3 text-body" value={text} onChange={e => { setText(e.target.value); if (validation?.field === "text") setValidation(null); }} />
      <p id={`${id}-limit`} className="mt-1 text-small tabular-nums text-ink-2">{text.length.toLocaleString("en-US")} / {limit.toLocaleString("en-US")} characters</p>
      <p id={`${id}-hint`} className="mt-2 text-small text-ink-2">Your {reply ? "reply" : "review"} will be public and cannot be edited here.</p>
    </div>
    {validation && <p id={`${id}-error`} role="alert" className="text-small text-danger">{validation.message}</p>}
    {error && <ErrorState className={REVIEW_ERROR} title={`Couldn’t publish your ${reply ? "reply" : "review"}`} message={error.message} traceId={error.traceId} />}
    <Button type="submit" loading={sending}>{sending ? "Publishing…" : reply ? "Publish reply" : "Publish review"}</Button>
    <p role="status" className="sr-only">{sending ? "Publishing. Please wait." : ""}</p>
  </form>;
}
