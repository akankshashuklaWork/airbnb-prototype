import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { configureAxe } from "vitest-axe";
import { configureApi } from "../lib/api";
import { buildDebate, type StateChange, type StreamMessage } from "../lib/debate";
import { Verdict } from "./DebateView";
import { alternativesOf } from "./WhyNot";

const axe = configureAxe({ rules: { region: { enabled: false } } });
let n = 0;
const at = (s: number) => new Date(Date.UTC(2026, 10, 30, 12, 0, s)).toISOString();
const msg = (event_type: string, s: number, payload: object): StreamMessage => ({
  seq: ++n, type: event_type === "ai.results.final" ? "final" : event_type === "ai.results.explained" ? "explained" : "debate_message",
  event_type, agent: "x", timestamp: at(s), payload,
});
const change = (state: string, s: number): StateChange => ({ type: "state_change", state, at: at(s) });
const rank = (...ids: string[]) => ids.map((id, i) => ({ property_id: id, score: 0.9 - i * 0.1 }));

function debate(runnerUp: string | null = "p-2") {
  return buildDebate([
    msg("debate.round.0.opinion", 1, { agent: "matcher", top1: "p-1", confidence: 0.8, reasons: ["cheap"], ranking: rank("p-1", "p-2", "p-3", "p-4") }),
    msg("debate.round.0.opinion", 2, { agent: "risk", top1: "p-1", confidence: 0.7, reasons: ["safe"], ranking: rank("p-1", "p-3", "p-5", "p-6", "p-7", "p-8") }),
    msg("ai.results.final", 3, { recommended_property_id: "p-1", runner_up_property_id: runnerUp, confidence: 0.7, outcome: "CONSENSUS", rationale: [], risks: [], dissent: [], limitations: [] }),
    msg("ai.results.explained", 4, { explanation_text: "We picked the cheaper place.", evidence_facts: [] }),
  ], [change("AWAITING_APPROVAL", 3)]);
}

const OUTSCORED = {
  property_id: "p-2", status: "OUTSCORED", rank: 2, decision_rule_applied: "A strict majority (2 of 2 non-abstaining votes) selected p-1.",
  scores: { this: 0.545455, winner: 0.583333, gap: 0.037878, ranked_count: 4 },
  factor_deltas: [
    { agent: "matcher", factor: "price_fit", this: 0.286364, winner: 0.35, delta: -0.063636 },
    { agent: "matcher", factor: "rating_fit", this: 0, winner: 0, delta: 0 },
    { agent: "value", factor: "amenity_extras", this: 0.15, winner: 0, delta: 0.15 },
  ],
  flipping_change: { needed_change: "lower the nightly price from $110.00 to $74.00", new_rank: 1 },
  changes_tested: [{}], constraints: [], availability: { checked: null, available: null }, measured_evidence: [],
  explanation_text: "p-2 ranked 2 of 4.",
};
const EXCLUDED = {
  property_id: "p-3", status: "EXCLUDED_BY_SEARCH", rank: null, scores: null, factor_deltas: [], flipping_change: null, changes_tested: [],
  constraints: [{ constraint: "guests", requested: 2, property_value: 1 }], availability: { checked: true, available: true },
  measured_evidence: [{ measure: "guests", requested: 2, value: 1, source: "stored request and listing facts" }],
  explanation_text: "p-3 was not considered because it sleeps 1 and you asked for 2 guests.",
};

const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });

beforeEach(() => {
  n = 0;
  configureApi({ getToken: () => "guest-token", onUnauthorized: vi.fn() });
  vi.stubGlobal("fetch", vi.fn());
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  configureApi({ getToken: () => null, onUnauthorized: () => undefined });
});

describe("which properties can be compared", () => {
  it("lists the runner-up first, then the others the agents ranked, without the recommended one, at most five", () => {
    // p-5 is third in the risk agent's list, p-4 fourth in the matcher's: the best position any agent gave decides
    expect(alternativesOf(debate("p-3"))).toEqual(["p-3", "p-2", "p-5", "p-4", "p-6"]);
  });
  it("works without a reported runner-up", () => {
    expect(alternativesOf(debate(null))).toEqual(["p-2", "p-3", "p-5", "p-4", "p-6"]);
  });
  it("is empty when only the recommendation was ranked", () => {
    const only = buildDebate([
      msg("debate.round.0.opinion", 1, { agent: "matcher", top1: "p-1", confidence: 0.8, reasons: [], ranking: rank("p-1") }),
      msg("ai.results.final", 2, { recommended_property_id: "p-1", confidence: 0.7, outcome: "CONSENSUS" }),
    ], [change("AWAITING_APPROVAL", 2)]);
    expect(alternativesOf(only)).toEqual([]);
  });
});

describe("the why-not panel on the recommendation card", () => {
  it("is absent without a task id and without alternatives", () => {
    render(<Verdict debate={debate()} />);
    expect(screen.queryByRole("heading", { name: "Why not another property?" })).toBeNull();
  });

  it("asks the server for the chosen property and shows the measured numbers apart from the summary", async () => {
    vi.mocked(fetch).mockResolvedValue(reply(200, { data: OUTSCORED }));
    render(<Verdict debate={debate()} taskId="task-9" />);
    await userEvent.click(screen.getByRole("button", { name: "Why not p-2?" }));
    expect(await screen.findByText("It scored lower than the recommendation.")).toBeInTheDocument();
    const [url, init] = vi.mocked(fetch).mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/ai/tasks/task-9/why-not/p-2");
    expect(init.method).toBe("GET");
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer guest-token");

    const measured = screen.getByRole("region", { name: "Measured comparison" });
    expect(within(measured).getByText(/Rank in this request:/).parentElement).toHaveTextContent("2 of 4");
    expect(within(measured).getByText(/Combined score:/).parentElement).toHaveTextContent("0.55 against 0.58 for p-1");
    const rows = within(measured).getAllByRole("row").slice(1).map((row) => row.textContent);
    expect(rows).toEqual(["Matcherprice fit0.290.35−0.06", "Value analystamenity extras0.150.00+0.15"]); // the equal rating_fit row is left out
    // the table scrolls sideways on a phone, so it must be reachable by keyboard (found by axe in a real browser)
    expect(screen.getByRole("region", { name: "Factor comparison table" })).toHaveAttribute("tabindex", "0");
    expect(within(screen.getByRole("region", { name: "What would change the result" })).getByText(/lower the nightly price from \$110\.00 to \$74\.00 \(it would rank 1\)/)).toBeInTheDocument();

    const summary = screen.getByRole("region", { name: "Summary" });
    expect(within(summary).getByText("p-2 ranked 2 of 4.")).toBeInTheDocument();
    expect(within(summary).getByText(/fixed template/)).toBeInTheDocument();
    expect(measured).not.toContainElement(screen.getByText("p-2 ranked 2 of 4."));
  });

  it("says when no tested change would put the property first", async () => {
    vi.mocked(fetch).mockResolvedValue(reply(200, { data: { ...OUTSCORED, flipping_change: null } }));
    render(<Verdict debate={debate()} taskId="task-9" />);
    await userEvent.click(screen.getByRole("button", { name: "Why not p-2?" }));
    expect(await screen.findByText(/None of the changes we tested/)).toBeInTheDocument();
  });

  it("shows which request limit a property did not meet", async () => {
    vi.mocked(fetch).mockResolvedValue(reply(200, { data: EXCLUDED }));
    render(<Verdict debate={debate()} taskId="task-9" />);
    await userEvent.click(screen.getByRole("button", { name: "Why not p-3?" }));
    expect(await screen.findByText("The search left it out because it does not fit what you asked for.")).toBeInTheDocument();
    expect(screen.getByText("Does not meet “guests”: you asked for 2, it has 1.")).toBeInTheDocument();
    expect(screen.getByText("Your dates: available when checked.")).toBeInTheDocument();
    expect(screen.getByText(/guests: requested 2, listing has 1 \(stored request and listing facts\)/)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "What would change the result" })).toBeNull();
  });

  it("explains a missing result and lets the guest retry, keeping the trace id", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(reply(409, { error: { code: "RESULT_NOT_READY", message: "x", trace_id: "trace-abc" } }))
      .mockResolvedValueOnce(reply(200, { data: OUTSCORED }));
    render(<Verdict debate={debate()} taskId="task-9" />);
    await userEvent.click(screen.getByRole("button", { name: "Why not p-2?" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The comparison is not ready yet. Try again in a moment.");
    expect(screen.getByText("Trace ID: trace-abc")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("It scored lower than the recommendation.")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("says the property is unknown on a 404 and offers no retry", async () => {
    vi.mocked(fetch).mockResolvedValue(reply(404, { error: { code: "PROPERTY_NOT_FOUND", message: "x" } }));
    render(<Verdict debate={debate()} taskId="task-9" />);
    await userEvent.click(screen.getByRole("button", { name: "Why not p-2?" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("We could not find that property in this request.");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("replaces the result when another property is chosen and marks the chosen button", async () => {
    vi.mocked(fetch).mockImplementation(async (url) => reply(200, { data: String(url).endsWith("/p-3") ? EXCLUDED : OUTSCORED }));
    render(<Verdict debate={debate()} taskId="task-9" />);
    await userEvent.click(screen.getByRole("button", { name: "Why not p-2?" }));
    await screen.findByText("It scored lower than the recommendation.");
    await userEvent.click(screen.getByRole("button", { name: "Why not p-3?" }));
    await waitFor(() => expect(screen.queryByText("It scored lower than the recommendation.")).toBeNull());
    expect(await screen.findByText("The search left it out because it does not fit what you asked for.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Why not p-3?" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Why not p-2?" })).toHaveAttribute("aria-pressed", "false");
  });

  it("has no accessibility violations with a result open", async () => {
    vi.mocked(fetch).mockResolvedValue(reply(200, { data: OUTSCORED }));
    const { container } = render(<Verdict debate={debate()} taskId="task-9" />);
    await userEvent.click(screen.getByRole("button", { name: "Why not p-2?" }));
    await screen.findByText("It scored lower than the recommendation.");
    expect((await axe(container)).violations).toEqual([]);
  });
});
