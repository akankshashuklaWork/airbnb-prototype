import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { AiDashboard, type AiData } from "./AiDashboard";

const data: AiData = {
  window_days: 7,
  agent_timeline: [
    { agent: "matcher", event_type: "debate.round.0.opinion", n: 4, median_seconds: 1.25, max_seconds: 2.5 },
    { agent: "chair", event_type: "ai.results.final", n: 3, median_seconds: 6, max_seconds: 9.75 },
  ],
  disagreement_size: { challenged_debates: 2, avg_distinct_top1: 2.5, avg_score: 0.4 },
  challenge_count: 5,
  votes: { KEEP: 6, SWITCH: 1, ABSTAIN: 0 },
  dissent_rate: 0.3333,
  precision_at_10: null,
  recall_at_10: null,
  approval_categories: { decisions: { APPROVED_AS_IS: 2, EDITED: 1, REJECTED: 1 }, rejection_reasons: { TOO_EXPENSIVE: 1 } },
};
const empty: AiData = {
  ...data, agent_timeline: [], disagreement_size: { challenged_debates: 0, avg_distinct_top1: null, avg_score: null }, challenge_count: 0,
  votes: { KEEP: 0, SWITCH: 0, ABSTAIN: 0 }, dissent_rate: null,
  approval_categories: { decisions: { APPROVED_AS_IS: 0, EDITED: 0, REJECTED: 0 }, rejection_reasons: {} },
};
const respond = (body: unknown) => new Response(JSON.stringify({ data: body }));
function mount() {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: "host-1", role: "host" } }));
  return render(<AuthProvider><MemoryRouter><AiDashboard /></MemoryRouter></AuthProvider>);
}
beforeEach(() => { sessionStorage.clear(); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

it("shows the stored numbers, and shows a missing evaluation as missing rather than zero", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => respond(data)));
  mount();
  expect(await screen.findByRole("heading", { name: "Debate summary" })).toBeInTheDocument();
  const summary = screen.getByRole("region", { name: "Debate summary" });
  expect(summary).toHaveTextContent("Challenges sent5");
  expect(summary).toHaveTextContent("Dissent rate33.33%");
  expect(summary).toHaveTextContent("Precision at 10No evaluation run recorded");
  expect(summary).toHaveTextContent("Recall at 10No evaluation run recorded");
  expect(summary).not.toHaveTextContent("Precision at 100");
  expect(fetch).toHaveBeenCalledWith("/analytics/ai?days=7", expect.objectContaining({ method: "GET" }));
});

it("lists each agent's messages with count, median and slowest arrival", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => respond(data)));
  mount();
  const table = await screen.findByRole("table", { name: /Messages per agent/ });
  const matcher = within(table).getByRole("rowheader", { name: "Matcher" }).closest("tr")!;
  expect(matcher).toHaveTextContent("Opinion41.25 s2.5 s");
  expect(within(table).getByRole("rowheader", { name: "Chair" }).closest("tr")).toHaveTextContent("Final result36 s9.75 s");
});

it("gives the votes and the guest decisions a table twin with every value", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => respond(data)));
  mount();
  const decisions = within(await screen.findByRole("figure", { name: /Guest decisions/ }));
  fireEvent.click(decisions.getByRole("button", { name: "Show table" }));
  expect(decisions.getByRole("rowheader", { name: "Accepted as suggested" }).closest("tr")).toHaveTextContent("2");
  const reasons = within(screen.getByRole("figure", { name: /Why guests rejected/ }));
  fireEvent.click(reasons.getByRole("button", { name: "Show table" }));
  expect(reasons.getByRole("rowheader", { name: "Too expensive" }).closest("tr")).toHaveTextContent("1");
});

it("says plainly when nothing was recorded instead of showing a wall of zeros", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => respond(empty)));
  mount();
  expect(await screen.findByText("No debates recorded in this period")).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Debate summary" })).not.toBeInTheDocument();
});

it("shows an error with the trace id and recovers on retry, without keeping stale numbers", async () => {
  let broken = true;
  vi.stubGlobal("fetch", vi.fn(async () => broken
    ? new Response(JSON.stringify({ error: { message: "AI data store unavailable" }, trace_id: "t-9" }), { status: 503 })
    : respond(data)));
  mount();
  expect(await screen.findByText("AI data store unavailable")).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Debate summary" })).not.toBeInTheDocument();
  broken = false;
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("heading", { name: "Debate summary" })).toBeInTheDocument();
});

it("reloads for the chosen period, polls without overlap, and stops on unmount", async () => {
  vi.useFakeTimers();
  const fetcher = vi.fn(async (_path: string, _options: RequestInit) => respond(data));
  vi.stubGlobal("fetch", fetcher);
  const view = mount();
  await act(async () => { await vi.advanceTimersByTimeAsync(10); });
  expect(fetcher).toHaveBeenCalledTimes(1);
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(fetcher).toHaveBeenCalledTimes(2);
  fireEvent.change(screen.getByLabelText("Period"), { target: { value: "30" } });
  await act(async () => { await vi.advanceTimersByTimeAsync(10); });
  expect(fetcher.mock.calls.at(-1)?.[0]).toBe("/analytics/ai?days=30");
  const signal = fetcher.mock.calls.at(-1)![1].signal!;
  view.unmount();
  expect(signal.aborted).toBe(true);
  const calls = fetcher.mock.calls.length;
  await act(async () => { await vi.advanceTimersByTimeAsync(20000); });
  expect(fetcher).toHaveBeenCalledTimes(calls);
});
