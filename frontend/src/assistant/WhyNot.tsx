import { useEffect, useState } from "react";
import { ApiError, get } from "../lib/api";
import type { Debate } from "../lib/debate";
import { agentName } from "./labels";
import { PropertyName } from "./RecommendedPlace";

/** Shape of GET /ai/tasks/{id}/why-not/{property_id} (docs/api-specification.md section 8). Only the parts the panel shows. */
interface Change { needed_change?: string; new_rank?: number | null }
interface FactorDelta { agent: string; factor: string; this: number; winner: number; delta: number }
interface Constraint { constraint?: string; requested?: unknown; property_value?: unknown }
export interface WhyNotData {
  property_id: string;
  status: string;
  rank?: number | null;
  decision_rule_applied?: string | null;
  scores?: { this: number; winner: number; gap: number; ranked_count?: number } | null;
  factor_deltas?: FactorDelta[];
  flipping_change?: Change | null;
  changes_tested?: unknown[];
  constraints?: Constraint[];
  availability?: { checked?: boolean | null; available?: boolean | null } | null;
  measured_evidence?: Record<string, unknown>[];
  explanation_text?: string | null;
}

export const WHY_NOT_STATUS: Record<string, string> = {
  RECOMMENDED: "This is the recommended property.",
  OUTSCORED: "It scored lower than the recommendation.",
  DECIDED_BY_RULE: "It had the top combined score, but the vote or the written rule chose another property.",
  FILTERED_OUT: "It was in the candidate list but is outside what you asked for.",
  NOT_AVAILABLE: "It was not available for your dates when the recommendation was checked.",
  NO_RECOMMENDATION: "No property was recommended for this request.",
  EXCLUDED_BY_SEARCH: "The search left it out because it does not fit what you asked for.",
  NOT_IN_CANDIDATES: "It was not among the properties the search found for this request.",
};

const MAX_CANDIDATES = 5;

/** Properties the agents ranked, other than the recommended one: the runner-up first, then by the best position any agent gave. */
export function alternativesOf(debate: Debate): string[] {
  const recommended = debate.final?.recommended_property_id;
  const best = new Map<string, number>();
  for (const opinion of debate.opinions) {
    (opinion.ranking ?? []).forEach((entry, index) => {
      best.set(entry.propertyId, Math.min(best.get(entry.propertyId) ?? Infinity, index));
    });
  }
  const ordered = [...best.entries()].sort((a, b) => a[1] - b[1] || a[0].localeCompare(b[0])).map(([id]) => id);
  const runnerUp = debate.final?.runner_up_property_id;
  const list = [runnerUp, ...ordered].filter((id): id is string => typeof id === "string" && id !== recommended);
  return [...new Set(list)].slice(0, MAX_CANDIDATES);
}

const num = (value: number) => value.toFixed(2);
const signed = (value: number) => `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(2)}`;
const show = (value: unknown) => (typeof value === "string" || typeof value === "number" || typeof value === "boolean" ? String(value) : "not recorded");

function errorText(error: ApiError): string {
  if (error.status === 404) return "We could not find that property in this request.";
  if (error.status === 409) return "The comparison is not ready yet. Try again in a moment.";
  return "The comparison is not available right now.";
}

function Result({ data, recommended }: { data: WhyNotData; recommended: string }) {
  const differing = (data.factor_deltas ?? []).filter((row) => Math.abs(row.delta) > 0.000001);
  const flip = data.flipping_change;
  const constraints = data.constraints ?? [];
  const availability = data.availability;
  const evidence = data.measured_evidence ?? [];
  return (
    <div className="mt-4 space-y-4">
      <p className="text-body font-medium">{WHY_NOT_STATUS[data.status] ?? "Compared with the recommendation."}</p>

      <section aria-labelledby={`measured-${data.property_id}`} className="rounded-md border border-line p-4">
        <h4 id={`measured-${data.property_id}`} className="text-small font-semibold">Measured comparison</h4>
        {data.scores ? (
          <dl className="mt-2 grid gap-x-6 gap-y-1 text-small sm:grid-cols-2">
            <div><dt className="inline text-ink-2">Rank in this request: </dt><dd className="inline">{data.rank ?? "not ranked"}{data.scores.ranked_count ? ` of ${data.scores.ranked_count}` : ""}</dd></div>
            <div><dt className="inline text-ink-2">Combined score: </dt><dd className="inline">{num(data.scores.this)} against {num(data.scores.winner)} for {recommended}</dd></div>
            <div><dt className="inline text-ink-2">Gap: </dt><dd className="inline">{num(data.scores.gap)}</dd></div>
          </dl>
        ) : <p className="mt-2 text-small text-ink-2">No scores were recorded for this property.</p>}

        {differing.length > 0 && (
          <div className="mt-3 overflow-x-auto" role="region" aria-label="Factor comparison table" tabIndex={0}>
            <table className="w-full min-w-[28rem] text-small">
              <caption className="pb-1 text-left text-caption text-ink-2">Factors that differ (score points; a negative difference favours the recommendation)</caption>
              <thead><tr className="text-left text-ink-2">
                <th scope="col" className="py-1 pr-3 font-medium">Agent</th>
                <th scope="col" className="py-1 pr-3 font-medium">Factor</th>
                <th scope="col" className="py-1 pr-3 text-right font-medium">This property</th>
                <th scope="col" className="py-1 pr-3 text-right font-medium">Recommended</th>
                <th scope="col" className="py-1 text-right font-medium">Difference</th>
              </tr></thead>
              <tbody>{differing.map((row) => (
                <tr key={`${row.agent}-${row.factor}`} className="border-t border-line">
                  <td className="py-1 pr-3">{agentName(row.agent)}</td>
                  <td className="py-1 pr-3">{row.factor.replace(/_/g, " ")}</td>
                  <td className="py-1 pr-3 text-right">{num(row.this)}</td>
                  <td className="py-1 pr-3 text-right">{num(row.winner)}</td>
                  <td className="py-1 text-right font-medium">{signed(row.delta)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
        {data.scores && differing.length === 0 && <p className="mt-2 text-small text-ink-2">No individual factor differs.</p>}

        {constraints.length > 0 && (
          <ul className="mt-3 list-disc pl-5 text-small">{constraints.map((c, i) => (
            <li key={i}>Does not meet “{show(c.constraint)}”: you asked for {show(c.requested)}, it has {show(c.property_value)}.</li>
          ))}</ul>
        )}
        {availability && typeof availability.checked === "boolean" && availability.checked && typeof availability.available === "boolean" && (
          <p className="mt-2 text-small">Your dates: {availability.available ? "available" : "not available"} when checked.</p>
        )}
        {evidence.length > 0 && (
          <ul className="mt-3 space-y-1 text-small">{evidence.map((item, i) => (
            <li key={i} className="text-ink-2">{show(item.measure)}: requested {show(item.requested)}, listing has {show(item.value)}{typeof item.source === "string" ? ` (${item.source})` : ""}</li>
          ))}</ul>
        )}
      </section>

      {data.status === "OUTSCORED" || data.status === "DECIDED_BY_RULE" ? (
        <section aria-labelledby={`flip-${data.property_id}`} className="rounded-md border border-line p-4">
          <h4 id={`flip-${data.property_id}`} className="text-small font-semibold">What would change the result</h4>
          {flip?.needed_change ? (
            <p className="mt-2 text-small">Smallest change we tested that puts it first: {flip.needed_change}{typeof flip.new_rank === "number" ? ` (it would rank ${flip.new_rank})` : ""}. This was found by re-running the scoring with the changed value.</p>
          ) : <p className="mt-2 text-small text-ink-2">None of the changes we tested (a lower price, a requested amenity, a cleared risk signal) would put it first.</p>}
        </section>
      ) : null}

      {data.decision_rule_applied && <p className="text-small text-ink-2">How the agents decided: {data.decision_rule_applied}</p>}

      {data.explanation_text && (
        <section aria-labelledby={`summary-${data.property_id}`} className="rounded-md bg-surface-muted p-4">
          <h4 id={`summary-${data.property_id}`} className="text-small font-semibold">Summary</h4>
          <p className="mt-2 text-body">{data.explanation_text}</p>
          <p className="mt-2 text-caption text-ink-2">Written from a fixed template filled with the numbers above, not a measured fact on its own.</p>
        </section>
      )}
    </div>
  );
}

export function WhyNot({ debate, taskId }: { debate: Debate; taskId: string }) {
  const recommended: string | undefined = debate.final?.recommended_property_id;
  const choices = alternativesOf(debate);
  const [selected, setSelected] = useState<string | null>(null);
  const [data, setData] = useState<WhyNotData | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setData(null);
    get<WhyNotData>(`/ai/tasks/${encodeURIComponent(taskId)}/why-not/${encodeURIComponent(selected)}`, { signal: controller.signal })
      .then((result) => { setData(result.data); setLoading(false); })
      .catch((cause) => {
        if (controller.signal.aborted) return;
        setError(cause instanceof ApiError ? cause : new ApiError(0, "UNKNOWN", "The comparison is not available right now."));
        setLoading(false);
      });
    return () => controller.abort();
  }, [selected, taskId, attempt]);

  if (!recommended || choices.length === 0) return null;
  return (
    <section aria-labelledby="why-not-h" className="mt-4 rounded-md border border-line p-4">
      <h3 id="why-not-h" className="text-small font-semibold">Why not another property?</h3>
      <p className="mt-1 text-small text-ink-2">Pick a property the agents considered to see how it compared with the recommendation.</p>
      <ul className="mt-3 flex flex-wrap gap-2">
        {choices.map((id) => (
          <li key={id}>
            <button
              type="button"
              aria-pressed={selected === id}
              onClick={() => setSelected(id)}
              className={`min-h-11 rounded-full border px-3 py-1.5 text-small break-all ${selected === id ? "border-accent bg-accent-soft font-medium" : "border-line"}`}
            >
              Why not <PropertyName propertyId={id} />?
            </button>
          </li>
        ))}
      </ul>
      <div aria-live="polite" className="min-w-0 break-words">
        {loading && <p role="status" className="mt-4 text-small text-ink-2">Comparing…</p>}
        {error && !loading && (
          <div className="mt-4 text-small">
            <p role="alert">{errorText(error)}</p>
            {error.traceId && <p className="mt-1 break-all text-caption text-ink-3">Trace ID: {error.traceId}</p>}
            {error.status !== 404 && <button type="button" className="mt-2 text-accent underline" onClick={() => setAttempt((n) => n + 1)}>Try again</button>}
          </div>
        )}
        {data && !loading && <Result data={data} recommended={recommended} />}
      </div>
    </section>
  );
}
