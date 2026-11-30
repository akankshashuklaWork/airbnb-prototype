import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ProtectedRoute, RoleGuard } from "../auth/guards";
import { formatDate, type Reservation } from "../booking/booking";
import { postWithDeadline } from "../booking/api";
import { type ApiError, type ApiResult } from "../lib/api";
import { generatedPhoto } from "../lib/photo";
import { dateLabel, problem, useThreadLabels, type Thread } from "../messages/data";
import { Button, ErrorState, Skeleton, StatusPill } from "../ui";
import { formatUsd } from "../ui/RatingPrice";
import { GuestActivity } from "./ActivityAnalytics";
import { PastStayReview } from "./PastStayReview";

const LINK = "inline-flex min-h-11 items-center rounded-md text-accent underline underline-offset-4 hover:text-accent-hover";
// Row titles are dark and bold (the whole row is the target), buttons-as-links look like buttons, section links are pills.
const TITLE_LINK = "inline-flex min-h-11 items-center rounded-md font-semibold text-ink underline-offset-4 hover:text-accent hover:underline";
const BUTTON_LINK = "inline-flex min-h-11 items-center rounded-md border border-line-input px-4 text-small font-medium text-ink transition-colors duration-150 hover:bg-surface-muted";
const PILL_LINK = "inline-flex min-h-11 shrink-0 items-center rounded-full border border-line-input px-4 text-small font-medium text-ink transition-colors duration-150 hover:bg-surface-muted";
/** Small decorative photo beside a row; the row's title is the accessible name, so the image has no alt text. */
function Thumb({ src, fallback }: { src?: string; fallback: string }) {
  return <img src={src || fallback} alt="" loading="lazy" onError={e => { if (e.currentTarget.src !== fallback) e.currentTarget.src = fallback; }} className="hidden size-16 shrink-0 rounded-lg bg-surface-muted object-cover sm:block" />;
}
const SECTIONS = ["Upcoming", "History", "Saved", "Messages", "Reviews", "Recommendation activity", "Analytics"];
const sectionId = (name: string) => name.toLowerCase().replaceAll(" ", "-");
const PAGE_SIZE = 3;
interface SavedPlace { property_id: string; title: string; city: string; state: string; nightly_price: number; status: string }

export function GuestDashboard() {
  const { session } = useAuth();
  return <ProtectedRoute><RoleGuard role="guest">
    {session?.user.role === "guest" && <Dashboard key={session.user.id} guestId={session.user.id} />}
  </RoleGuard></ProtectedRoute>;
}

function Dashboard({ guestId }: { guestId: string }) {
  return <div className="mx-auto max-w-5xl space-y-8">
    <header>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-h1 font-semibold">Guest dashboard</h1>
        <Link to="/" className={BUTTON_LINK}>Explore stays</Link>
      </div>
      <p className="mt-2 text-ink-2">Your trips, saved places and conversations, together.</p>
      <nav aria-label="Dashboard sections" className="-mx-1 mt-5 flex gap-2 overflow-x-auto px-1 pb-2">
        {SECTIONS.map(name => <a key={name} className={PILL_LINK} href={`#${sectionId(name)}`}>{name}</a>)}
      </nav>
    </header>
    <PagedSection<Reservation> title="Upcoming" description="Stays and requests with a future check-out date, including stays in progress. Newest requests first."
      path="/bookings/byGuest" body={{ guest_id: guestId, upcoming: true }} empty="No upcoming stays or requests"
      row={stay => <StayRow key={stay.reservation_id} stay={stay} />} />
    <PagedSection<Reservation> title="History" description="Reservations whose check-out date has passed, including today. Newest requests first."
      path="/bookings/byGuest" body={{ guest_id: guestId, upcoming: false }} empty="No past reservations yet"
      row={stay => <StayRow key={stay.reservation_id} stay={stay} />} />
    <PagedSection<SavedPlace> title="Saved" description="Places you’ve saved for another trip."
      path="/properties/saved" body={{}} empty="No saved places yet"
      row={place => <li key={place.property_id} className="flex flex-col items-start justify-between gap-3 py-4 sm:flex-row sm:items-center sm:gap-4">
        <Thumb fallback={generatedPhoto(place.property_id)} />
        <div className="min-w-0 flex-1 break-words">
          {place.status === "ACTIVE" ? <Link className={TITLE_LINK} to={`/property/${encodeURIComponent(place.property_id)}`}>{place.title}<span className="sr-only"> — view stay details</span></Link> : <h3 className="font-semibold">{place.title}</h3>}
          <p className="text-small text-ink-2">{place.city}, {place.state}{place.status !== "ACTIVE" && " · Not accepting bookings"}</p>
        </div>
        <p className="text-small text-ink-2"><span className="font-semibold tabular-nums text-ink">{formatUsd(place.nightly_price)}</span> / night</p>
      </li>} />
    <PagedSection<Thread> title="Messages" description="Your latest conversations. Open a conversation to read and reply."
      path="/threads/byUser" body={{ user_id: guestId }} empty="No conversations yet" latestOnly totalLabel="conversations"
      row={thread => <ThreadRow key={thread.thread_id} thread={thread} guestId={guestId} />}
      action={<Link className={LINK} to="/messages">Open inbox</Link>} />
    <PagedSection<Reservation> title="Reviews" description="Your reviews and host replies for past stays. Newest requests first."
      path="/bookings/byGuest" body={{ guest_id: guestId, upcoming: false }} empty="No past stays to review yet" totalLabel="past stays"
      row={stay => <PastStayReview key={stay.reservation_id} reservation={stay} />} />
    <GuestActivity guestId={guestId} />
  </div>;
}

function Panel({ title, description, children, action }: { title: string; description?: string; children: ReactNode; action?: ReactNode }) {
  const id = sectionId(title);
  return <section id={id} aria-labelledby={`${id}-heading`} className="scroll-mt-24 rounded-xl border border-line bg-surface p-5 shadow-sm sm:p-6">
    <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
      <div><h2 id={`${id}-heading`} tabIndex={-1} className="text-h2 font-semibold">{title}</h2>{description && <p className="mt-2 max-w-prose text-small text-ink-2">{description}</p>}</div>
      {action}
    </div>
    {children}
  </section>;
}

// `latestOnly`: the endpoint pages itself (20 a page) and refuses a `page_size` field (POST /threads/byUser takes user_id and
// page only, api-specification 5), so the section asks for page 1, shows the newest PAGE_SIZE rows and links to the full list.
function PagedSection<T>({ title, description, path, body, empty, row, action, totalLabel = "total", latestOnly = false }: {
  title: string; description: string; path: string; body: { guest_id?: string; upcoming?: boolean; user_id?: string }; empty: string; row: (item: T) => ReactNode; action?: ReactNode; totalLabel?: string; latestOnly?: boolean;
}) {
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [result, setResult] = useState<ApiResult<T[]> | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const { guest_id, upcoming, user_id } = body;
  useEffect(() => {
    const controller = new AbortController();
    setResult(null); setError(null);
    postWithDeadline<T[]>(path, latestOnly ? { user_id, page: 1 } : { guest_id, upcoming, user_id, page, page_size: PAGE_SIZE }, { signal: controller.signal }).then(value => {
      if (!controller.signal.aborted) setResult(value);
    }).catch(error => { if (!controller.signal.aborted) setError(problem(error)); });
    return () => controller.abort();
  }, [path, guest_id, upcoming, user_id, page, retry, latestOnly]);
  const total = result?.page?.total ?? result?.data.length ?? 0;
  return <Panel title={title} description={description} action={action}>
    {error ? <ErrorState title={`Couldn’t load ${title.toLowerCase()}`} message={error.message} traceId={error.traceId} onRetry={() => setRetry(n => n + 1)} className="border-0 py-5 [&_button]:min-h-11 [&_code]:text-ink-2" /> : !result ?
      <div role="status" aria-label={`Loading ${title.toLowerCase()}`} className="space-y-3 py-3"><Skeleton className="h-5 w-2/3" /><Skeleton className="h-4 w-1/2" /><span className="sr-only">Loading</span></div> : <>
        {result.data.length ? <ul className="divide-y divide-line">{(latestOnly ? result.data.slice(0, PAGE_SIZE) : result.data).map(row)}</ul> : <p className="py-4 text-ink-2">{page > 1 ? "No more results on this page." : empty}</p>}
      </>}
    {latestOnly && total > PAGE_SIZE && <p role="status" className="mt-4 border-t border-line pt-4 text-small tabular-nums text-ink-2">Showing the latest {PAGE_SIZE} of {total} {totalLabel}. Open the inbox for the rest.</p>}
    {!latestOnly && (page > 1 || total > PAGE_SIZE) && <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
      <p role="status" className="text-small tabular-nums text-ink-2">Page {page}{result && ` · ${total} ${totalLabel}`}</p>
      <div className="flex gap-2"><Button variant="secondary" size="sm" className="min-h-11" disabled={page === 1 || !result} onClick={() => setPage(n => n - 1)}>Previous</Button><Button variant="secondary" size="sm" className="min-h-11" disabled={!result || page * PAGE_SIZE >= total} onClick={() => setPage(n => n + 1)}>Next</Button></div>
    </div>}
  </Panel>;
}

function StayRow({ stay }: { stay: Reservation }) {
  const [label, setLabel] = useState("Stay details");
  const [photo, setPhoto] = useState<string | undefined>();
  useEffect(() => {
    const controller = new AbortController();
    postWithDeadline<{ title: string; city: string; images?: { url: string }[] }>("/properties/get", { property_id: stay.property_id }, { signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) { setLabel([data.title, data.city].filter(Boolean).join(" · ")); setPhoto(data.images?.[0]?.url); } }).catch(() => {});
    return () => controller.abort();
  }, [stay.property_id]);
  return <li className="flex flex-col items-start justify-between gap-3 py-4 sm:flex-row sm:items-center sm:gap-4">
    <Thumb src={photo} fallback={generatedPhoto(stay.property_id)} />
    <div className="min-w-0 flex-1 break-words"><Link className={TITLE_LINK} to={`/trips/${encodeURIComponent(stay.reservation_id)}`}>{label}</Link>
      <p className="text-small text-ink-2">{formatDate(stay.check_in)} – {formatDate(stay.check_out)} · {stay.guest_count} {stay.guest_count === 1 ? "guest" : "guests"}</p>
      <p className="mt-1 break-all text-caption text-ink-3">Reference: {stay.reservation_id}</p>
      {stay.review_prompt && <Link className={`${LINK} mt-1`} to={`/trips/${encodeURIComponent(stay.reservation_id)}#review`}>Review your stay</Link>}
    </div><StatusPill kind="reservation" status={stay.status} />
  </li>;
}

function ThreadRow({ thread, guestId }: { thread: Thread; guestId: string }) {
  const { name, place } = useThreadLabels(thread, guestId);
  return <li className="py-4"><Link className="block min-w-0 rounded-md hover:bg-surface-muted" to={`/messages/${encodeURIComponent(thread.thread_id)}`}>
    <div className="flex flex-wrap items-center justify-between gap-2"><span className="break-words font-semibold text-ink">{name}</span>{thread.unread_count > 0 && <span className="rounded-full bg-accent-soft px-3 py-1 text-small font-semibold text-accent">{thread.unread_count} unread</span>}</div>
    <p className="mt-1 break-words text-small text-ink-2">{place}</p>
    <p className="mt-2 line-clamp-2 break-words text-small">{thread.last_message?.message_text || "No messages yet"}</p>
    {thread.last_message && <p className="mt-1 text-caption text-ink-3">{dateLabel(thread.last_message.timestamp)}</p>}
  </Link></li>;
}
