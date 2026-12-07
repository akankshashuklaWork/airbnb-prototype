import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Check, MapPin, Zap, ShieldCheck } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { useLive } from "../auth/useLive";
import { ApiError } from "../lib/api";
import { generatedPhoto } from "../lib/photo";
import { Button, EmptyState, ErrorState, Skeleton, TextField } from "../ui";
import { estimatePrice, formatDate, nightsBetween, readAttempt, saveAttempt, today, validateTrip, type Attempt, type BookingRequest, type Listing } from "./booking";
import { PriceSummary } from "./PriceSummary";
import { postWithDeadline } from "./api";
import { ViewerCount } from "../presence/ViewerCount";
import { uuid } from "../lib/uuid";

const STEPS = [
  { label: "Review trip", heading: "Review your trip" },
  { label: "Message host", heading: "Say hello to your host" },
  { label: "Confirm & request", heading: "Confirm and request" },
];

export function BookingPage() {
  const { propertyId = "" } = useParams();
  const { session } = useAuth();
  return <BookingFlow key={`${session!.user.id}:${propertyId}`} propertyId={propertyId} guestId={session!.user.id} />;
}

function BookingFlow({ propertyId, guestId }: { propertyId: string; guestId: string }) {
  const [query] = useSearchParams();
  const navigate = useNavigate();
  const [attempt, setAttempt] = useState(() => readAttempt(guestId, propertyId));
  const [trip, setTrip] = useState<BookingRequest>(() => attempt?.request ?? {
    property_id: propertyId, check_in: query.get("check_in") ?? "", check_out: query.get("check_out") ?? "", guest_count: Number(query.get("guests") ?? 1),
  });
  const [step, setStep] = useState(attempt ? 2 : 0);
  const [listing, setListing] = useState<Listing | null>(null);
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [retry, setRetry] = useState(0);
  const [error, setError] = useState<ApiError | null>(null);
  const [validation, setValidation] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  // US-23 (REQ-RT-01): nights somebody else just took or blocked, from the property's live channel. Pairs "start/end".
  const [taken, setTaken] = useState<string[]>([]);
  useLive([`property:${propertyId}`], frame => {
    if (frame?.type !== "availability.changed" || !frame.data?.start_date) return;
    const night = `${frame.data.start_date}/${frame.data.end_date}`;
    if (frame.data.action === "RESERVE" || frame.data.action === "BLOCK") setTaken(current => [...new Set([...current, night])].slice(-20));
    else if (frame.data.action === "RELEASE" || frame.data.action === "UNBLOCK") setTaken(current => current.filter(item => item !== night));
  });
  const busy = useRef(false);
  const mounted = useRef(true);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => { heading.current?.focus(); }, [step]);
  useEffect(() => {
    if (attempt?.reservationId) navigate(`/trips/${encodeURIComponent(attempt.reservationId)}`, { replace: true });
  }, [attempt, navigate]);
  useEffect(() => {
    const controller = new AbortController();
    setLoadError(null);
    postWithDeadline<Listing>("/properties/get", { property_id: propertyId }, { signal: controller.signal })
      .then(({ data }) => setListing(data))
      .catch(e => { if (!controller.signal.aborted) setLoadError(e); });
    return () => controller.abort();
  }, [propertyId, retry]);

  async function submit() {
    if (busy.current) return;
    const problem = attempt ? null : validateTrip(trip, listing!.capacity);
    if (problem) { setValidation(problem); setStep(0); return; }
    const current: Attempt = attempt ?? { key: uuid(), request: { ...trip, guest_message: trip.guest_message?.trim() || undefined } };
    busy.current = true; setSending(true); setError(null); setAttempt(current);
    // Save before sending: a lost response or refresh must reuse the exact request and key.
    saveAttempt(guestId, propertyId, current);
    try {
      const { data } = await postWithDeadline<{ reservation_id: string }>("/bookings/request", current.request, { idempotencyKey: current.key });
      const accepted = { ...current, reservationId: data.reservation_id };
      if (readAttempt(guestId, propertyId)?.key === current.key) saveAttempt(guestId, propertyId, accepted);
      if (mounted.current) setAttempt(accepted);
    } catch (e) {
      if (!mounted.current) return;
      const failure = e as ApiError;
      setError(failure);
      // The API replays an accepted request before it validates, so a 400 or 422 here (even on a retry) means this key
      // was never accepted. Clear it and send the guest back to fix the dates; keeping it would leave them stuck.
      if (failure.status === 400 || failure.status === 422) {
        saveAttempt(guestId, propertyId, null); setAttempt(null);
        setValidation(failure.message); setStep(0);
      }
    } finally {
      busy.current = false;
      if (mounted.current) setSending(false);
    }
  }

  function advance(event: FormEvent) {
    event.preventDefault();
    const problem = validateTrip(trip, listing!.capacity);
    setValidation(problem);
    if (!problem) { setError(null); setStep(step + 1); }
  }

  if (loadError && !attempt) return <ErrorState title="We couldn’t load this stay" message={loadError.message} traceId={loadError.traceId} onRetry={() => setRetry(n => n + 1)} />;
  if (!listing && !attempt) return <div role="status" className="space-y-6"><span>Loading your stay…</span><Skeleton className="h-16 w-2/3" /><Skeleton className="h-64 w-full" /></div>;
  if (listing?.status !== "ACTIVE" && !attempt) return <EmptyState title="This stay is unavailable" description="This listing is not accepting requests right now." action={<Link className="inline-flex min-h-11 items-center text-accent underline" to="/">Explore stays</Link>} />;
  const datesTaken = !attempt && !!trip.check_in && !!trip.check_out && taken.some(item => {
    const [start, end] = item.split("/");
    return start < trip.check_out && end > trip.check_in;  // the same overlap the calendar uses: [check_in, check_out)
  });
  const nights = nightsBetween(trip.check_in, trip.check_out);
  const price = listing && Number.isInteger(nights) && nights > 0 && nights <= 30 ? estimatePrice(nights, listing.nightly_price, listing.cleaning_fee) : null;
  return <section className="mx-auto max-w-5xl">
    <nav aria-label="Booking progress" className="mb-8">
      <ol className="grid grid-cols-3 gap-3 text-small">{STEPS.map(({ label }, index) => <li key={label} aria-current={index === step ? "step" : undefined} className={`flex flex-col gap-2 border-t-4 pt-3 sm:flex-row sm:items-center ${index <= step ? "border-accent" : "border-line"} ${index === step ? "font-semibold text-accent" : "text-ink-2"}`}>
        <span className={`flex size-8 shrink-0 items-center justify-center rounded-full ${index === step ? "bg-accent text-white" : "bg-surface-muted"}`}>{index < step ? <Check className="size-4" aria-label="Complete" /> : index + 1}</span>{label}
      </li>)}</ol>
    </nav>
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-12">
      <div>
        <h1 ref={heading} tabIndex={-1} className="text-h1 font-semibold">{STEPS[step].heading}</h1>
        {datesTaken && <p role="alert" className="mt-4 rounded-md border border-line bg-surface-muted p-4 text-small">Some of these nights were just taken by someone else. Choose different dates, or request anyway and we will tell you right away.</p>}
        <div className="my-6 border-b border-line pb-6"><h2 className="text-h3 font-semibold">{listing?.title ?? "Your selected stay"}</h2>{listing && <p className="mt-2 flex items-center gap-2 text-small text-ink-2"><MapPin className="size-4" aria-hidden="true" />{listing.city}, {listing.state}</p>}
          <Link className="mt-2 inline-flex min-h-11 items-center rounded-md text-accent underline underline-offset-4" to={`/property/${encodeURIComponent(propertyId)}/reviews`}>Read guest reviews</Link>
        </div>
        <ViewerCount propertyId={propertyId} />
        {step === 0 && <form noValidate onSubmit={advance} className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField label="Check-in" type="date" required min={today()} value={trip.check_in} onChange={e => setTrip({ ...trip, check_in: e.target.value })} />
            <TextField label="Check-out" type="date" required min={trip.check_in || today()} value={trip.check_out} onChange={e => setTrip({ ...trip, check_out: e.target.value })} />
          </div>
          <TextField label="Guests" type="number" required min={1} max={Math.min(listing!.capacity, 16)} step={1} hint={`Up to ${listing!.capacity} guests`} value={trip.guest_count || ""} onChange={e => setTrip({ ...trip, guest_count: Number(e.target.value) })} />
          {validation && <p role="alert" className="text-small text-danger">{validation}</p>}
          <Button type="submit" className="w-full sm:w-auto">Continue</Button>
        </form>}
        {step === 1 && <form onSubmit={advance} className="space-y-6">
          <p className="text-ink-2">Share a little about your trip or when you plan to arrive. You can leave this blank.</p>
          <div><label className="text-small font-medium" htmlFor="guest-message">Message to your host (optional)</label>
            <textarea id="guest-message" className="mt-2 min-h-40 w-full resize-y rounded-lg border border-line-input bg-surface p-3 text-body" maxLength={1000} aria-describedby="message-limit" value={trip.guest_message ?? ""} onChange={e => setTrip({ ...trip, guest_message: e.target.value })} />
            <p id="message-limit" className="mt-1 text-small text-ink-2">{trip.guest_message?.length ?? 0} / 1,000 characters</p>
          </div>
          <div className="flex gap-3"><Button variant="secondary" onClick={() => setStep(0)}>Back</Button><Button type="submit">Continue</Button></div>
        </form>}
        {step === 2 && <div className="space-y-6">
          <dl className="divide-y divide-line rounded-xl border border-line px-5 [&>div]:py-4"><div><dt className="text-small text-ink-2">Dates</dt><dd className="mt-1 font-medium">{formatDate(trip.check_in)} – {formatDate(trip.check_out)}</dd></div>
            <div><dt className="text-small text-ink-2">Guests</dt><dd className="mt-1">{trip.guest_count}</dd></div>
            <div><dt className="text-small text-ink-2">Message to host</dt><dd className="mt-1 whitespace-pre-wrap break-words">{trip.guest_message?.trim() || "No message added"}</dd></div>
          </dl>
          <p className="flex items-start gap-3 rounded-xl bg-surface-muted p-4 text-small text-ink-2">{listing?.instant_book ? <Zap className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden="true" /> : <ShieldCheck className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden="true" />}<span>{listing?.instant_book ? "This stay confirms right away if the dates are still free. It does not need host approval." : "Your stay is confirmed only after the host approves your request."}</span></p>
          {attempt && !sending && <p className="text-small text-ink-2">Your request is saved in this tab. Retry to check or finish sending it without creating another reservation.</p>}
          {error && <ErrorState title="Your request needs attention" message={error.message} traceId={error.traceId} />}
          <div className="flex flex-wrap gap-3">{!attempt && <Button variant="secondary" onClick={() => setStep(1)}>Back</Button>}
            <Button size="lg" loading={sending} onClick={submit}>{sending ? "Sending request…" : attempt ? "Retry request" : "Request to book"}</Button>
          </div>
        </div>}
      </div>
      <PriceSummary price={price} photoUrl={listing?.images?.[0]?.url} fallbackPhotoUrl={generatedPhoto(propertyId)} />
    </div>
  </section>;
}
