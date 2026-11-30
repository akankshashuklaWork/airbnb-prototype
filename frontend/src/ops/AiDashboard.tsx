import { useEffect, useId, useState, type ReactNode } from "react";
import { useAuth } from "../auth/AuthContext";
import { ApiError, get } from "../lib/api";
import { EmptyState, ErrorState } from "../ui";
import { BarChartCard, SegmentedBarCard } from "../ui/charts";
import { OpsLayout } from "./OpsPages";

export interface AiData {
  window_days: number;
  agent_timeline: { agent: string; event_type: string; n: number; median_seconds: number; max_seconds: number }[];
  disagreement_size: { challenged_debates: number; avg_distinct_top1: number | null; avg_score: number | null };
  challenge_count: number;
  votes: { KEEP: number; SWITCH: number; ABSTAIN: number };
  dissent_rate: number | null;
  precision_at_10: number | null;
  recall_at_10: number | null;
  approval_categories: { decisions: Record<string, number>; rejection_reasons: Record<string, number> };
}

const REFRESH_MS = 5000;
const DEADLINE_MS = 4500;
const PERIODS = [1, 7, 30, 90];
const isVisible = () => document.visibilityState !== "hidden";
const number = (value: number) => value.toLocaleString("en-US", { maximumFractionDigits: 2 });
const seconds = (value: number) => `${number(value)} s`;
const percent = (value: number) => `${number(value * 100)}%`;

const MESSAGES: Record<string, string> = {
  "ai.requests.parsed": "Requirements read",
  "debate.round.0.opinion": "Opinion",
  "debate.round.1.challenge": "Challenge",
  "debate.round.1.response": "Response",
  "debate.round.2.response": "Final-round response",
  "debate.round.2.vote": "Vote",
  "ai.results.final": "Final result",
  "ai.results.explained": "Explanation",
  "ai.results.approval": "Guest decision",
};
const DECISIONS: Record<string, string> = { APPROVED_AS_IS: "Accepted as suggested", EDITED: "Edited before accepting", REJECTED: "Rejected" };
const messageName = (eventType: string) => MESSAGES[eventType] ?? eventType;
const agentName = (agent: string) => agent.charAt(0).toUpperCase() + agent.slice(1);
const reasonName = (key: string) => key === "null" || key === "" || key === "undefined" ? "No reason given" : key.replace(/_/g, " ").toLowerCase().replace(/^./, (c) => c.toUpperCase());

function useAiData(days: number) {
  const { session } = useAuth();
  const [data, setData] = useState<AiData | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    setData(null); setError(null);
    if (!session) return;
    let disposed = false;
    let busy = false;
    let controller: AbortController | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function refresh() {
      if (disposed || busy || !isVisible()) return;
      busy = true;
      const request = new AbortController(); controller = request;
      const deadline = setTimeout(() => request.abort(), DEADLINE_MS);
      try {
        const result = await get<AiData>(`/analytics/ai?days=${days}`, { signal: request.signal });
        if (!disposed && !request.signal.aborted) { setData(result.data); setError(null); }
      } catch (cause) {
        if (!disposed && isVisible()) {
          setData(null);
          setError(cause instanceof ApiError ? cause : new ApiError(0, "TIMEOUT", "The AI numbers took too long to load. Try again."));
        }
      } finally {
        clearTimeout(deadline); busy = false;
        if (!disposed && isVisible()) timer = setTimeout(refresh, REFRESH_MS);
      }
    }
    function visibility() {
      clearTimeout(timer);
      if (!isVisible()) controller?.abort();
      else void refresh();
    }
    void refresh(); document.addEventListener("visibilitychange", visibility);
    return () => { disposed = true; clearTimeout(timer); controller?.abort(); document.removeEventListener("visibilitychange", visibility); };
  }, [days, session?.token, retry]);
  return { data, error, reload: () => setRetry((value) => value + 1) };
}

function Metrics({ items }: { items: { label: string; value: ReactNode; note: string }[] }) {
  return (
    <dl className="grid gap-x-8 sm:grid-cols-2 lg:grid-cols-3">
      {items.map((item) => (
        <div key={item.label} className="border-b border-line py-4">
          <dt className="text-small text-ink-2">{item.label}</dt>
          <dd className="mt-1 text-h3 font-semibold tabular-nums">{item.value}</dd>
          <dd className="mt-1 max-w-prose text-small text-ink-2">{item.note}</dd>
        </div>
      ))}
    </dl>
  );
}

function Timeline({ rows }: { rows: AiData["agent_timeline"] }) {
  const longest = Math.max(0.001, ...rows.map((row) => row.median_seconds));
  return (
    <section aria-labelledby="timeline-heading" className="min-w-0 space-y-3">
      <h2 id="timeline-heading" className="text-h2 font-semibold">Agent publication timeline</h2>
      <p className="max-w-prose text-small text-ink-2">How many messages each agent sent, and how many seconds after the request was created the median and the slowest one arrived.</p>
      {rows.length === 0 ? <p className="text-small text-ink-2">No agent messages recorded in this period.</p> : (
        // relative: the sr-only header text is absolutely positioned; without a positioned parent it escapes the scroll box and widens the page
        <div role="region" aria-label="Timeline table, scrollable" tabIndex={0} className="relative overflow-x-auto rounded-lg border border-line">
          <table className="w-full min-w-[34rem] text-left text-small">
            <caption className="sr-only">Messages per agent and kind, with median and slowest arrival in seconds</caption>
            <thead className="bg-surface-muted text-ink-2">
              <tr><th scope="col" className="px-3 py-2 font-medium">Agent</th><th scope="col" className="px-3 py-2 font-medium">Message</th><th scope="col" className="px-3 py-2 text-right font-medium">Sent</th><th scope="col" className="px-3 py-2 text-right font-medium">Median</th><th scope="col" className="px-3 py-2 text-right font-medium">Slowest</th><th scope="col" className="px-3 py-2 font-medium"><span className="sr-only">Median as a bar</span></th></tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={`${row.agent}/${row.event_type}`} className="border-t border-line">
                  <th scope="row" className="px-3 py-2 font-medium">{agentName(row.agent)}</th>
                  <td className="px-3 py-2">{messageName(row.event_type)}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{row.n}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{seconds(row.median_seconds)}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{seconds(row.max_seconds)}</td>
                  <td className="w-32 px-3 py-2" aria-hidden="true"><div className="h-2 rounded-full bg-accent" style={{ width: `${Math.max(2, (row.median_seconds / longest) * 100)}%` }} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function AiDashboard() {
  const [days, setDays] = useState(7);
  const periodId = useId();
  const { data, error, reload } = useAiData(days);
  const empty = data !== null && data.agent_timeline.length === 0 && data.challenge_count === 0
    && Object.values(data.approval_categories.decisions).every((n) => n === 0);

  return (
    <OpsLayout title="AI debates" intro="How the agents behaved in the debates, from the stored messages: who published when, how much they disagreed, votes, dissent and guest decisions. Refreshes every five seconds while this page is visible.">
      <div className="flex flex-col gap-8">
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor={periodId} className="text-small font-medium">Period</label>
          <select id={periodId} value={days} onChange={(event) => setDays(Number(event.target.value))} className="min-h-11 rounded-md border border-line-input bg-surface px-3 text-small">
            {PERIODS.map((value) => <option key={value} value={value}>{value === 1 ? "Last day" : `Last ${value} days`}</option>)}
          </select>
          <span className="text-small text-ink-2">Counted back from now</span>
        </div>

        {error ? <ErrorState headingLevel={2} title="AI numbers are unavailable" message={error.message} traceId={error.traceId} onRetry={reload} className="[&_code]:text-ink-2 [&_button]:min-h-11" />
          : !data ? <p role="status">Loading AI numbers…</p>
          : empty ? <EmptyState headingLevel={2} title="No debates recorded in this period" description={`Nothing was recorded in the last ${days === 1 ? "day" : `${days} days`}. Ask the assistant for a stay, or pick a longer period.`} />
          : <Content data={data} />}
      </div>
    </OpsLayout>
  );
}

function Content({ data }: { data: AiData }) {
  const d = data.disagreement_size;
  const decisions = Object.keys(DECISIONS);
  const reasons = Object.entries(data.approval_categories.rejection_reasons);
  return (
    <>
      <section aria-labelledby="summary-heading" className="space-y-2">
        <h2 id="summary-heading" className="text-h2 font-semibold">Debate summary</h2>
        <Metrics items={[
          { label: "Debates with a disagreement", value: d.challenged_debates, note: "Debates where the chair challenged agents because their first choices differed." },
          { label: "Challenges sent", value: data.challenge_count, note: "All challenge messages in the period, of any kind." },
          { label: "Different first choices", value: d.avg_distinct_top1 === null ? "No debates yet" : number(d.avg_distinct_top1), note: "Average number of different properties the agents put first, over the disagreements." },
          { label: "Disagreement score", value: d.avg_score === null ? "No debates yet" : number(d.avg_score), note: "Average disagreement score the chair recorded, over the disagreements." },
          { label: "Dissent rate", value: data.dissent_rate === null ? "No final results yet" : percent(data.dissent_rate), note: "Share of final results that list at least one dissent." },
          { label: "Precision at 10", value: data.precision_at_10 === null ? "No evaluation run recorded" : number(data.precision_at_10), note: "From the latest stored evaluation run, not from this period." },
          { label: "Recall at 10", value: data.recall_at_10 === null ? "No evaluation run recorded" : number(data.recall_at_10), note: "From the latest stored evaluation run, not from this period." },
        ]} />
      </section>
      <Timeline rows={data.agent_timeline} />
      <section aria-labelledby="outcomes-heading" className="space-y-4">
        <h2 id="outcomes-heading" className="text-h2 font-semibold">Votes and guest decisions</h2>
        <div className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-2">
          <SegmentedBarCard title="Votes" description="Votes cast in the final round of each debate." partLabel="Vote" emptyText="No votes recorded in this period."
            parts={[{ name: "Keep", value: data.votes.KEEP }, { name: "Switch", value: data.votes.SWITCH }, { name: "Abstain", value: data.votes.ABSTAIN }]} />
          <BarChartCard title="Guest decisions" description="What guests did with a recommendation in this period." categoryLabel="Decision" horizontal
            categories={decisions.map((key) => DECISIONS[key])} series={[{ name: "Decisions", values: decisions.map((key) => data.approval_categories.decisions[key] ?? 0) }]} />
          <div className="min-w-0 lg:col-span-2">
            <BarChartCard title="Why guests rejected" description="The reason category chosen on each rejection." categoryLabel="Reason" horizontal emptyText="No rejections in this period."
              categories={reasons.map(([key]) => reasonName(key))} series={[{ name: "Rejections", values: reasons.map(([, count]) => count) }]} />
          </div>
        </div>
      </section>
    </>
  );
}
