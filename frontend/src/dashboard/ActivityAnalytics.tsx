import { useEffect, useId, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ApiError, get } from "../lib/api";
import { ErrorState } from "../ui";
import { BarChartCard, FunnelCard, LineChartCard } from "../ui/charts";
import { formatUsd } from "../ui/RatingPrice";

interface GuestData {
  bookings_by_day: { date: string; count: number }[];
  reservation_status_summary: Record<string, number>;
  saved_activity: { date: string; saved: number; unsaved: number }[];
  avg_match_score: number | null;
  recommendation_approvals: { APPROVED_AS_IS: number; EDITED: number; REJECTED: number };
}
interface HostData {
  funnel: { views: number; saves: number; requests: number; approved: number; conversion: { view_to_request: number | null; request_to_approved: number | null } };
  occupancy_rate: number | null;
  avg_nightly_price: number | null;
  revenue_trend: { date: string; amount: number }[];
  cancellations: { count: number; rate: number | null };
  rating_trend: { date: string; avg: number | null }[];
  response_time: { avg_minutes: number | null; p50_minutes: number | null };
}
const isVisible = () => document.visibilityState !== "hidden";
const number = (value: number) => value.toLocaleString("en-US", { maximumFractionDigits: 2 });
const percent = (value: number | null) => value === null ? "Not available" : `${number(value * 100)}%`;
const minutes = (value: number | null) => value === null ? "No answered requests" : `${number(value)} min`;
const dayFormatter = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const dayTick = (date: string) => dayFormatter.format(new Date(`${date}T00:00:00Z`));

function useActivity<T>(role: "guest" | "host", userId: string, days: number) {
  const { session } = useAuth();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    setData(null); setError(null);
    if (session?.user.id !== userId || session.user.role !== role) return;
    let disposed = false;
    let busy = false;
    let controller: AbortController | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function refresh() {
      if (disposed || busy || !isVisible()) return;
      busy = true;
      const request = new AbortController(); controller = request;
      const deadline = setTimeout(() => request.abort(), 4500);
      try {
        const result = await get<T>(`/analytics/${role}/dashboard?${role}_id=${encodeURIComponent(userId)}&days=${days}`, { signal: request.signal });
        if (!disposed && !request.signal.aborted) { setData(result.data); setError(null); }
      } catch (cause) {
        if (!disposed && isVisible()) {
          setData(null);
          setError(cause instanceof ApiError ? cause : new ApiError(0, "TIMEOUT", "Activity took too long to load. Try again."));
        }
      } finally {
        clearTimeout(deadline); busy = false;
        if (!disposed && isVisible()) timer = setTimeout(refresh, 1000);
      }
    }
    function visibility() {
      clearTimeout(timer);
      if (!isVisible()) controller?.abort();
      else void refresh();
    }
    void refresh(); document.addEventListener("visibilitychange", visibility);
    return () => { disposed = true; clearTimeout(timer); controller?.abort(); document.removeEventListener("visibilitychange", visibility); };
  }, [role, userId, days, session?.token, session?.user.id, session?.user.role, retry]);
  return { data, error, reload: () => setRetry(value => value + 1) };
}
function Period({ days, setDays }: { days: number; setDays: (value: number) => void }) {
  const id = useId();
  return <div className="flex flex-wrap items-center gap-3"><label htmlFor={id} className="text-small font-medium">Activity period</label>
    <select id={id} value={days} onChange={event => setDays(Number(event.target.value))} className="min-h-11 rounded-md border border-line-input bg-surface px-3 text-small">
      {[7, 30, 90].map(value => <option key={value} value={value}>Last {value} days</option>)}
    </select><span className="text-small text-ink-2">UTC dates, including today</span></div>;
}
function Metrics({ items }: { items: { label: string; value: ReactNode; note?: string }[] }) {
  return <dl className="grid gap-x-8 sm:grid-cols-2">{items.map(item => <div key={item.label} className="border-b border-line py-4">
    <dt className="text-small text-ink-2">{item.label}</dt><dd className="mt-1 text-h3 font-semibold tabular-nums">{item.value}</dd>
    {item.note && <dd className="mt-1 max-w-prose text-small text-ink-2">{item.note}</dd>}
  </div>)}</dl>;
}
function QueryState({ error, reload }: { error: ApiError | null; reload: () => void }) {
  return error ? <ErrorState headingLevel={3} title="Activity is unavailable" message={error.message} traceId={error.traceId} onRetry={reload} className="[&_code]:text-ink-2 [&_button]:min-h-11" /> : <p role="status">Loading activity…</p>;
}
export function GuestActivity({ guestId }: { guestId: string }) {
  const [days, setDays] = useState(30);
  const { data, error, reload } = useActivity<GuestData>("guest", guestId, days);
  const labels: Record<string, string> = { PENDING: "Requested", CONFIRMED: "Approved", DECLINED: "Declined", REJECTED: "Unavailable", CANCELLED: "Cancelled", EXPIRED: "Expired" };
  return <>
    <section id="recommendation-activity" aria-labelledby="recommendation-activity-heading" className="scroll-mt-24 space-y-4 border-t border-line pt-6">
      <h2 id="recommendation-activity-heading" tabIndex={-1} className="text-h2 font-semibold">Recommendation activity</h2>
      <p className="text-small text-ink-2">Recorded decisions in the selected activity period. Individual recommendation history is not available yet.</p>
      {data && <Metrics items={[
        { label: "Accepted as suggested", value: data.recommendation_approvals.APPROVED_AS_IS },
        { label: "Edited before accepting", value: data.recommendation_approvals.EDITED },
        { label: "Rejected suggestions", value: data.recommendation_approvals.REJECTED },
        { label: "Average match score", value: data.avg_match_score === null ? "No observed match scores" : percent(data.avg_match_score), note: "Observed matcher scores for selected stays; not the assistant’s confidence." },
      ]} />}
      {!data && <p className="text-small text-ink-2">{error ? "Recommendation totals are unavailable. Retry in Analytics below." : "Recommendation totals will appear when activity loads."}</p>}
      <Link className="inline-flex min-h-11 items-center rounded-md text-accent underline underline-offset-4" to="/assistant">Find a stay with the assistant</Link>
    </section>
    <section id="analytics" aria-labelledby="analytics-heading" className="scroll-mt-24 space-y-5 border-t border-line pt-6">
      <h2 id="analytics-heading" tabIndex={-1} className="text-h2 font-semibold">Analytics</h2>
      <Period days={days} setDays={setDays} />
      <p className="max-w-prose text-small text-ink-2">Bookings use your reservation records. Saved and recommendation activity includes recorded events only; earlier activity may be missing. Updates refresh while this page is visible.</p>
      {!data ? <QueryState error={error} reload={reload} /> : <div className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-2">
        <BarChartCard title="Bookings by day" description="Requests created during the activity period, across all statuses." tickFormat={dayTick} categories={data.bookings_by_day.map(row => row.date)} series={[{ name: "Bookings", values: data.bookings_by_day.map(row => row.count) }]} />
        <BarChartCard title="Current reservation statuses" description="Current status of all your reservations, across all dates." categoryLabel="Status" horizontal categories={Object.keys(labels).map(key => labels[key])} series={[{ name: "Reservations", values: Object.keys(labels).map(key => data.reservation_status_summary[key]) }]} />
        <div className="min-w-0 lg:col-span-2"><BarChartCard title="Saved activity" description="Recorded save and unsave actions during the activity period." tickFormat={dayTick} categories={data.saved_activity.map(row => row.date)} series={[{ name: "Saved", values: data.saved_activity.map(row => row.saved) }, { name: "Unsaved", values: data.saved_activity.map(row => row.unsaved) }]} /></div>
      </div>}
    </section>
  </>;
}
export function HostActivity({ hostId }: { hostId: string }) {
  const [days, setDays] = useState(30);
  const { data, error, reload } = useActivity<HostData>("host", hostId, days);
  return <section aria-labelledby="host-activity-heading" className="space-y-5 border-b border-line pb-8">
    <h2 id="host-activity-heading" className="text-h2 font-semibold">Portfolio activity</h2>
    <Period days={days} setDays={setDays} />
    <p className="max-w-prose text-small text-ink-2">Current listings and reservation records, plus recorded activity. Earlier events and deleted listings may be missing. Updates refresh while this page is visible.</p>
    {!data ? <QueryState error={error} reload={reload} /> : <>
      <Metrics items={[
        { label: "Booked-night occupancy", value: percent(data.occupancy_rate), note: "Confirmed nights ÷ (current listings × days). Includes draft and inactive listings; blocked nights remain in the denominator." },
        { label: "Average nightly price", value: data.avg_nightly_price === null ? "No current listings" : formatUsd(data.avg_nightly_price), note: "Current listing prices, across your non-deleted portfolio." },
        { label: "Cancellations", value: `${data.cancellations.count} · ${percent(data.cancellations.rate)}`, note: "Currently cancelled reservations among requests created in this period." },
        { label: "Average response time", value: minutes(data.response_time.avg_minutes), note: "First human host decision or reply; responses made in this period. Automatic and unanswered requests are excluded." },
        { label: "Median response time", value: minutes(data.response_time.p50_minutes) },
        { label: "Views to requests", value: percent(data.funnel.conversion.view_to_request), note: "Recorded activity-count ratio, not a conversion probability; it may exceed 100%." },
        { label: "Requests to approvals", value: percent(data.funnel.conversion.request_to_approved) },
      ]} />
      <div className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-2">
        <FunnelCard title="Recorded listing activity" description="Actions during the period, including decisions on earlier requests. Ratios compare activity counts." stages={[
          { name: "Views", value: data.funnel.views }, { name: "Saves", value: data.funnel.saves }, { name: "Requests", value: data.funnel.requests }, { name: "Approved", value: data.funnel.approved },
        ]} />
        <LineChartCard title="Accommodation revenue" description="Stored nightly rent on currently confirmed stay nights; excludes fees, cancelled stays and payouts." tickFormat={dayTick} categories={data.revenue_trend.map(row => row.date)} series={[{ name: "Revenue", values: data.revenue_trend.map(row => row.amount) }]} valueFormat={formatUsd} />
        <div className="min-w-0 lg:col-span-2"><LineChartCard title="Review ratings" description="Average new-review rating each day. Gaps mean no recorded review, not zero stars." tickFormat={dayTick} categories={data.rating_trend.map(row => row.date)} series={[{ name: "Stars", values: data.rating_trend.map(row => row.avg) }]} valueFormat={number} /></div>
      </div>
    </>}
  </section>;
}
