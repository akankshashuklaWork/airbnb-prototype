import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { NavLink, useNavigate, useParams } from "react-router-dom";
import { ApiError, get } from "../lib/api";
import { Button, EmptyState, ErrorState, TextField } from "../ui";
import { BarChartCard, LineChartCard } from "../ui/charts";

export interface PlatformData {
  window_minutes: number;
  events_by_topic: Record<string, number>;
  throughput_per_min: { minute: string; count: number }[];
  retry_count: number;
  rejected_envelopes: number;
  avg_workflow_latency_ms: number | null;
  consumer_lag: { group: string; topic: string; lag: number }[] | null;
  dlq_count: number | null;
  kafka_available: boolean;
}

export interface TraceRow {
  source: "event_log" | "step_log";
  timestamp: string;
  event_type: string | null;
  topic?: string | null;
  actor_id?: string | null;
  service?: string | null;
  status?: string | null;
  latency_ms?: number | null;
  error?: string | null;
}

const number = (value: number) => value.toLocaleString("en-US", { maximumFractionDigits: 2 });
const minuteTick = (value: string) => value.slice(11, 16);
export const TRACE_PATTERN = /^[A-Za-z0-9_-]{1,64}$/;

function useAnalytics<T>(path: string | null, refreshMs: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    setData(null);
    setError(null);
    if (!path) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const controller = new AbortController();
    const load = async () => {
      try {
        const result = await get<T>(path, { signal: controller.signal });
        if (active) { setData(result.data); setError(null); }
      } catch (cause) {
        if (active && !controller.signal.aborted) setError(cause instanceof ApiError ? cause : new ApiError(0, "UNKNOWN", "Could not load this data."));
      }
      if (active && refreshMs > 0) timer = setTimeout(load, refreshMs);
    };
    void load();
    return () => { active = false; controller.abort(); clearTimeout(timer); };
  }, [path, refreshMs, revision]);
  return { data, error, reload: () => setRevision(value => value + 1) };
}

export function OpsLayout({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  const tab = ({ isActive }: { isActive: boolean }) =>
    `inline-flex min-h-11 items-center rounded-md px-4 text-body ${isActive ? "bg-accent text-white" : "text-ink hover:bg-surface-muted"}`;
  return <section className="space-y-6">
    <nav aria-label="Operations" className="flex flex-wrap gap-2 border-b border-line pb-3">
      <NavLink className={tab} to="/ops/platform">Platform</NavLink>
      <NavLink className={tab} to="/ops/ai">AI debates</NavLink>
      <NavLink className={tab} to="/ops/trace">Trace explorer</NavLink>
    </nav>
    <div><h1 className="text-h1 font-semibold">{title}</h1><p className="mt-2 max-w-prose text-ink-2">{intro}</p></div>
    {children}
  </section>;
}

function Tiles({ items }: { items: { label: string; value: string }[] }) {
  return <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
    {items.map(item => <div key={item.label} className="rounded-lg border border-line p-4">
      <dt className="text-small text-ink-2">{item.label}</dt>
      <dd className="mt-1 text-h3 font-semibold tabular-nums">{item.value}</dd>
    </div>)}
  </dl>;
}

function Period({ options, value, onChange, unit }: { options: number[]; value: number; onChange: (value: number) => void; unit: string }) {
  return <div className="flex flex-col gap-1.5">
    <label htmlFor="ops-period" className="text-small font-medium text-ink">Time window</label>
    <select id="ops-period" className="min-h-11 w-48 rounded-md border border-line-input bg-surface px-3 text-body text-ink" value={value} onChange={event => onChange(Number(event.target.value))}>
      {options.map(option => <option key={option} value={option}>{`Last ${option} ${unit}`}</option>)}
    </select>
  </div>;
}

export function PlatformDashboard() {
  const [minutes, setMinutes] = useState(60);
  const { data, error, reload } = useAnalytics<PlatformData>(`/analytics/platform?minutes=${minutes}`, 5000);
  const topics = data ? Object.keys(data.events_by_topic) : [];
  return <OpsLayout title="Platform" intro="Kafka traffic, consumer lag, retries, dead letters and rejected envelopes, from the event and step logs. Refreshes every 5 seconds.">
    <Period options={[15, 60, 240, 1440]} value={minutes} onChange={setMinutes} unit="minutes" />
    {error && data && <p role="status" className="text-small text-ink-2">The latest refresh failed, so these are the last numbers loaded. It will try again shortly.</p>}
    {error && !data ? <ErrorState headingLevel={2} message={error.message} traceId={error.traceId} onRetry={reload} />
      : !data ? <p role="status">Loading platform numbers...</p>
      : <>
        <Tiles items={[
          { label: "Events in window", value: number(Object.values(data.events_by_topic).reduce((sum, n) => sum + n, 0)) },
          { label: "Retries", value: number(data.retry_count) },
          { label: "Dead-letter messages", value: data.dlq_count === null ? "Kafka unavailable" : number(data.dlq_count) },
          { label: "Rejected envelopes", value: number(data.rejected_envelopes) },
          { label: "Average step latency", value: data.avg_workflow_latency_ms === null ? "No timed steps" : `${number(data.avg_workflow_latency_ms)} ms` },
          { label: "Total consumer lag", value: data.consumer_lag === null ? "Kafka unavailable" : number(data.consumer_lag.reduce((sum, row) => sum + row.lag, 0)) },
        ]} />
        <h2 className="sr-only">Charts</h2>
        <div className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-2">
          <LineChartCard title="Throughput" description="Events recorded per minute." categoryLabel="Minute (UTC)" tickFormat={minuteTick}
            categories={data.throughput_per_min.map(row => row.minute)} series={[{ name: "Events", values: data.throughput_per_min.map(row => row.count) }]} />
          <BarChartCard title="Events by topic" description="Events recorded in the window, dead-letter topics included." categoryLabel="Topic" horizontal
            state={topics.length ? "ready" : "empty"} emptyText="No events in this window."
            categories={topics} series={[{ name: "Events", values: topics.map(topic => data.events_by_topic[topic]) }]} />
        </div>
        <section aria-labelledby="lag-heading" className="space-y-3">
          <h2 id="lag-heading" className="text-h2 font-semibold">Consumer lag</h2>
          {data.consumer_lag === null ? <p className="text-ink-2">Kafka could not be read, so lag is not shown.</p>
            : data.consumer_lag.length === 0 ? <p className="text-ink-2">No consumer groups reported.</p>
            : <div className="overflow-x-auto"><table className="w-full text-left text-small">
              <caption className="sr-only">Messages each consumer group has not processed yet</caption>
              <thead><tr className="border-b border-line"><th scope="col" className="py-2 pr-4">Group</th><th scope="col" className="py-2 pr-4">Topic</th><th scope="col" className="py-2 text-right">Lag</th></tr></thead>
              <tbody>{data.consumer_lag.map(row => <tr key={`${row.group}:${row.topic}`} className="border-b border-line">
                <td className="py-2 pr-4 break-all">{row.group}</td><td className="py-2 pr-4 break-all">{row.topic}</td><td className="py-2 text-right tabular-nums">{number(row.lag)}</td>
              </tr>)}</tbody>
            </table></div>}
        </section>
      </>}
  </OpsLayout>;
}

export function TraceExplorer() {
  const { traceId = "" } = useParams();
  const navigate = useNavigate();
  const [draft, setDraft] = useState(traceId);
  const traceInput = useRef<HTMLInputElement>(null);
  const [invalid, setInvalid] = useState("");
  useEffect(() => setDraft(traceId), [traceId]);
  const valid = TRACE_PATTERN.test(traceId);
  const { data, error, reload } = useAnalytics<{ trace_id: string; count: number; timeline: TraceRow[] }>(
    valid ? `/analytics/trace/${encodeURIComponent(traceId)}` : null, 0,
  );
  function submit(event: FormEvent) {
    event.preventDefault();
    const value = draft.trim();
    if (!TRACE_PATTERN.test(value)) { setInvalid("Enter a trace ID, for example trace-1234."); traceInput.current?.focus(); return; }
    setInvalid("");
    navigate(`/ops/trace/${encodeURIComponent(value)}`);
  }
  return <OpsLayout title="Trace explorer" intro="Every Kafka event and service step recorded for one trace ID, in time order. Use it to follow one booking or one recommendation from start to end.">
    <form role="search" aria-label="Find a trace" className="flex flex-wrap items-end gap-3" onSubmit={submit}>
      <TextField ref={traceInput} label="Trace ID" value={draft} maxLength={64} error={invalid || undefined} onChange={event => { setDraft(event.target.value); setInvalid(""); }} />
      <Button type="submit">Show trace</Button>
    </form>
    {!traceId ? <EmptyState headingLevel={2} title="Enter a trace ID" description="Trace IDs appear on recommendations, bookings and error messages." />
      : !valid ? <EmptyState headingLevel={2} title="That is not a trace ID" description="Use letters, numbers, dashes or underscores." />
      : error ? <ErrorState headingLevel={2} message={error.message} traceId={error.traceId} onRetry={reload} />
      : !data ? <p role="status">Loading trace...</p>
      : data.count === 0 ? <EmptyState headingLevel={2} title="Nothing recorded for this trace" description="Check the ID, or wait a moment if the work just started." />
      : <section aria-labelledby="timeline-heading" className="space-y-3">
        <h2 id="timeline-heading" className="text-h2 font-semibold">{data.count} recorded {data.count === 1 ? "step" : "steps"}</h2>
        <div className="overflow-x-auto" role="region" aria-label="Trace timeline table" tabIndex={0}><table className="w-full text-left text-small">
          <caption className="sr-only">Timeline for trace {data.trace_id}</caption>
          <thead><tr className="border-b border-line">
            <th scope="col" className="py-2 pr-4">Time (UTC)</th><th scope="col" className="py-2 pr-4">Source</th><th scope="col" className="py-2 pr-4">Event</th>
            <th scope="col" className="py-2 pr-4">Where</th><th scope="col" className="py-2 pr-4">Status</th><th scope="col" className="py-2 text-right">Latency</th>
          </tr></thead>
          <tbody>{data.timeline.map((row, index) => <tr key={index} className="border-b border-line align-top">
            <td className="py-2 pr-4 tabular-nums">{row.timestamp.replace("T", " ").replace("Z", "")}</td>
            <td className="py-2 pr-4">{row.source === "event_log" ? "Kafka event" : "Service step"}</td>
            <td className="py-2 pr-4 break-all">{row.event_type ?? "Unknown"}</td>
            <td className="py-2 pr-4 break-all">{row.source === "event_log" ? row.topic ?? "" : row.service ?? ""}</td>
            <td className="py-2 pr-4">{row.status ?? "Published"}{row.error ? <span className="block text-danger">{row.error}</span> : null}</td>
            <td className="py-2 text-right tabular-nums">{typeof row.latency_ms === "number" ? `${number(row.latency_ms)} ms` : ""}</td>
          </tr>)}</tbody>
        </table></div>
      </section>}
  </OpsLayout>;
}
