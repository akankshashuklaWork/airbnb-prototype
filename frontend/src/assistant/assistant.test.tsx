import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { configureAxe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { RoleGuard } from "../auth/guards";
import { buildDebate, type StateChange, type StreamMessage } from "../lib/debate";
import { AssistantPage } from "./AssistantPage";
import { announcements } from "./announce";
import { AgentRows, Requirements, Rounds, Verdict } from "./DebateView";
import { TaskPage } from "./TaskPage";
import { words } from "./labels";

const axe = configureAxe({ rules: { region: { enabled: false } } });
let n = 0;
const at = (s: number) => new Date(Date.UTC(2026, 10, 24, 12, 0, s)).toISOString();
const msg = (event_type: string, s: number, payload: object): StreamMessage => ({
  seq: ++n, type: event_type === "ai.results.final" ? "final" : event_type === "ai.results.explained" ? "explained" : "debate_message",
  event_type, agent: "x", timestamp: at(s), payload,
});
const change = (state: string, s: number): StateChange => ({ type: "state_change", state, at: at(s) });

const DEBATE = [
  msg("ai.requests.parsed", 1, { requirements: { city: "San Jose", guests: 2, amenities: ["parking", "kitchen"], notes: { deep: 1 } } }),
  msg("debate.round.0.opinion", 3, { agent: "matcher", top1: "property-0001", confidence: 0.82, reasons: ["cheap", "has parking"], ranking: [{ property_id: "property-0001", score: 0.82 }, { property_id: "property-0002", score: 0.7 }] }),
  msg("debate.round.0.opinion", 4, { agent: "risk", top1: "property-0002", confidence: 0.6, reasons: ["safer host"] }),
  msg("debate.round.1.challenge", 6, { challenge_id: "c1", to_agent: "risk", kind: "DISAGREEMENT", question: "Why not property-0001?", subject_property_id: "property-0002", rival_property_id: "property-0001", disagreement: { score: 0.5 } }),
  msg("debate.round.1.challenge", 6, { challenge_id: "c2", to_agent: "auditor", kind: "AUDIT", question: "Is the ranking fair?", subject_property_id: "property-0001", disagreement: {} }),
  msg("debate.round.2.response", 7, { challenge_id: "c1", agent: "risk", answer: "Its host cancels often" }),
  msg("debate.round.2.response", 7, { challenge_id: "c2", agent: "auditor", answer: "The ranking is fair" }),
  msg("debate.round.2.vote", 8, { agent: "matcher", vote: "SWITCH", chosen_property_id: "property-0002", reason: "safer" }),
  msg("debate.round.2.vote", 9, { agent: "auditor", vote: "ABSTAIN", reason: "not enough evidence" }),
  msg("ai.results.final", 11, { recommended_property_id: "property-0002", runner_up_property_id: "property-0001", confidence: 0.7, outcome: "RESOLVED_BY_RULE", rationale: ["safer host"], risks: ["pricier"], dissent: [{ agent: "matcher", reason: "preferred the cheaper one" }], missing_agents: [{ agent: "value", reason: "value analyst did not answer" }], limitations: ["value analyst did not answer"] }),
  msg("ai.results.explained", 12, { explanation_text: "We picked the safer place.", evidence_facts: [{ fact: "Host cancels 12% of stays", source_ref: "x" }] }),
];
const FULL = buildDebate(DEBATE, [change("WAITING", 0), change("IN_DEBATE", 3), change("AWAITING_APPROVAL", 11)]);
const para = (text: string) => screen.getByText((_, el) => el?.tagName === "P" && el.textContent === text);
const CODES = /RESOLVED_BY_RULE|CONSENSUS|AWAITING_APPROVAL|IN_DEBATE|TIMED_OUT|DISAGREEMENT|ABSTAIN|SWITCH/;

describe("pieces of the debate screen", () => {
  it("shows what was understood as chips, skipping empty and nested values", () => {
    render(<Requirements requirements={{ city: "San Jose", guests: 2, amenities: ["parking", "kitchen"], notes: { deep: 1 }, budget: null, pets: "" }} />);
    const chips = screen.getAllByRole("listitem").map((c) => c.textContent);
    expect(chips).toEqual(["city: San Jose", "guests: 2", "amenities: parking, kitchen"]);
    render(<Requirements requirements={null} />);
    expect(screen.getByText("Nothing yet.")).toBeInTheDocument();
  });

  it("shows parser warnings so the guest can complete missing requirements", () => {
    render(<Requirements requirements={{ city: null, guests: null }} warnings={["Please include a destination city."]} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Please include a destination city.");
  });

  it("lists all six agents with a word for their state, not colour alone", () => {
    render(<AgentRows agents={FULL.agents} />);
    const rows = screen.getAllByRole("listitem");
    expect(rows).toHaveLength(6);
    expect(within(rows[1]).getByText("Matcher")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Completed")).toBeInTheDocument();
    expect(within(rows[3]).getByText("Timed out")).toBeInTheDocument(); // value: named missing in the final result
    expect(screen.getByRole("list")).not.toHaveAttribute("aria-live"); // one status line announces; rows are not live regions
  });

  it("shows opinions, challenges with their answers, and votes in plain words", () => {
    render(<Rounds debate={FULL} />);
    expect(para("Prefers property-0001, 82% sure")).toBeInTheDocument();
    expect(para("Prefers property-0002, 60% sure")).toBeInTheDocument();
    expect(screen.getByText("cheap")).toBeInTheDocument();
    expect(screen.getByText("Why not property-0001?")).toBeInTheDocument();
    expect(screen.getByText(/to Risk checker · disagreement 50%/)).toBeInTheDocument();
    expect(screen.getByText(/Fairness check · to Fairness auditor/)).toBeInTheDocument();
    expect(screen.getByText("Its host cancels often")).toBeInTheDocument();
    expect(para("Matcher: Switch → property-0002")).toBeInTheDocument();
    expect(para("Fairness auditor: Abstain")).toBeInTheDocument();
  });

  it("says nothing yet in each round before anything arrived", () => {
    render(<Rounds debate={buildDebate([], [])} />);
    expect(screen.getByText("No opinions yet.")).toBeInTheDocument();
    expect(screen.getByText("No challenges yet.")).toBeInTheDocument();
    expect(screen.getByText("No votes yet.")).toBeInTheDocument();
    for (const name of ["Round 1: first opinions", "Round 2: challenges", "Round 3: votes"]) {
      expect(screen.getByRole("region", { name })).not.toHaveAttribute("aria-live");
    }
  });

  it("shows the verdict with its reasons, dissent and limits, and keeps the generated explanation apart from measured evidence", () => {
    render(<Verdict debate={FULL} />);
    expect(screen.getByText("Decided by the written rule after a disagreement")).toBeInTheDocument();
    expect(screen.getAllByText("property-0002")).toHaveLength(2);
    expect(screen.getByText(/70% confident/)).toBeInTheDocument();
    expect(screen.getByText("property-0001")).toBeInTheDocument();
    expect(screen.getByText("Matcher: preferred the cheaper one")).toBeInTheDocument();
    expect(screen.getByText("Value analyst: value analyst did not answer")).toBeInTheDocument();
    expect(screen.getByText("We picked the safer place.")).toBeInTheDocument();
    expect(screen.getByText("This explanation is generated text, not a measured fact.")).toBeInTheDocument();
    expect(screen.getByText("Host cancels 12% of stays")).toBeInTheDocument();
    expect(screen.getByText("Matcher score: 70%")).toBeInTheDocument();
    expect(screen.getByText("Matcher score: 82%")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Fairness review" })).toBeInTheDocument();
    expect(screen.getByText("Auditor vote: Abstain")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Measured evidence" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Generated explanation" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve recommendation" })).not.toBeInTheDocument();
  });

  it("says so when there is nothing to recommend, and what the guest decided", () => {
    const none = buildDebate([msg("ai.results.final", 1, { outcome: "NO_MATCH", confidence: 0, missing_agents: [] })], []);
    render(<Verdict debate={none} />);
    expect(screen.getByText("No place to recommend")).toBeInTheDocument();
    const decided = buildDebate([...DEBATE, msg("ai.results.approval", 20, { decision: "EDITED" })], [change("COMPLETED", 20)]);
    render(<Verdict debate={decided} />);
    expect(screen.getByText("You approved it with changes.")).toBeInTheDocument();
  });

  it("shows no raw codes anywhere and has no accessibility violations", async () => {
    const { container } = render(<main><Requirements requirements={FULL.requirements} /><AgentRows agents={FULL.agents} /><Rounds debate={FULL} /><Verdict debate={FULL} /></main>);
    expect(container.textContent).not.toMatch(CODES);
    expect((await axe(container)).violations).toEqual([]);
  });

  it("turns whatever a list item is into words", () => {
    expect(words("plain")).toBe("plain");
    expect(words({ agent: "risk", reason: "unsafe", n: 3 })).toBe("risk: unsafe");
    expect(words(7)).toBe("7");
  });
});

describe("what a screen reader hears (announcements)", () => {
  const before = buildDebate([], [change("WAITING", 0)]);
  const upto = (count: number) => buildDebate(DEBATE.slice(0, count), [change("WAITING", 0), change("IN_DEBATE", 3)]);

  it("is silent for the first screen and for nothing new", () => {
    expect(announcements(null, FULL)).toEqual([]);
    expect(announcements(FULL, FULL)).toEqual([]);
    expect(announcements(upto(3), buildDebate(DEBATE.slice(0, 3), [change("WAITING", 0), change("IN_DEBATE", 3)]))).toEqual([]);
  });
  it("says one short sentence for each real change", () => {
    expect(announcements(before, buildDebate([DEBATE[1]], []))).toEqual(["Matcher has finished."]);
    expect(announcements(upto(3), upto(4))).toEqual(["Risk checker is working.", "A challenge was raised for Risk checker."]);
    expect(announcements(upto(6), upto(7))).toEqual(["Fairness auditor has finished."]);
    expect(announcements(upto(7), upto(8))).toEqual(["1 vote is in."]);
    expect(announcements(upto(8), upto(9))).toEqual(["2 votes are in."]);
    expect(announcements(upto(9), upto(10))).toEqual(["Value analyst timed out.", "Chair has finished.", "The recommendation is ready."]);
  });
  it("turns a long replay into one sentence instead of reading everything aloud", () => {
    expect(announcements(before, FULL)).toEqual(["The debate has several new updates."]);
  });
  it("names an agent that timed out or failed", () => {
    const timedOut = buildDebate([], [change("WAITING", 0)]);
    timedOut.agents.value = "TIMED_OUT";
    expect(announcements(before, timedOut)).toEqual(["Value analyst timed out."]);
  });
});

describe("request form", () => {
  const Where = () => <p data-testid="where">{useLocation().pathname}</p>;
  const ui = () => render(<AuthProvider><MemoryRouter initialEntries={["/assistant"]}><AssistantPage /><Where /></MemoryRouter></AuthProvider>);
  afterEach(() => vi.unstubAllGlobals());

  it("asks for a little more text before sending anything", async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    ui();
    await userEvent.type(screen.getByLabelText("Your request"), "short");
    await userEvent.click(screen.getByRole("button", { name: "Ask the agents" }));
    expect(screen.getByRole("alert")).toHaveTextContent("at least 10 characters");
    expect(screen.getByLabelText("Your request")).toHaveFocus();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("sends the question and goes to the live page of the new task", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ data: { task_id: "task-77", state: "WAITING" }, trace_id: "t" }), { status: 202 })));
    ui();
    await userEvent.type(screen.getByLabelText("Your request"), "Two nights in Rome with parking");
    expect(screen.getByText("31 of 1000 characters")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Ask the agents" }));
    expect(await screen.findByText("/assistant/task-77")).toBeInTheDocument();
  });

  it("shows the service's own message when it refuses, and lets the guest try again", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ error: { code: "EVENT_BUS_UNAVAILABLE", message: "Event bus unavailable; the event was not sent" } }), { status: 503 })));
    ui();
    await userEvent.type(screen.getByLabelText("Your request"), "Two nights in Rome with parking");
    await userEvent.click(screen.getByRole("button", { name: "Ask the agents" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Event bus unavailable");
    expect(screen.getByRole("button", { name: "Ask the agents" })).toBeEnabled();
  });
});

describe("live task page", () => {
  class Sock {
    static all: Sock[] = [];
    onopen: (() => void) | null = null; onmessage: ((e: { data: string }) => void) | null = null; onclose: ((e: { code: number }) => void) | null = null;
    constructor(readonly url: string) { Sock.all.push(this); }
    close() {}
    open() { act(() => this.onopen?.()); }
    send(m: object) { act(() => this.onmessage?.({ data: JSON.stringify(m) })); }
    end(code: number) { act(() => this.onclose?.({ code })); }
  }
  const signedIn = (role: "guest" | "host") => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));
  const page = () => render(
    <AuthProvider><MemoryRouter initialEntries={["/assistant/task-1"]}><Routes>
      <Route element={<RoleGuard role="guest" />}><Route path="/assistant/:taskId" element={<TaskPage />} /></Route>
    </Routes></MemoryRouter></AuthProvider>,
  );
  beforeEach(() => { Sock.all = []; sessionStorage.clear(); vi.stubGlobal("WebSocket", Sock); });
  afterEach(() => vi.unstubAllGlobals());

  it("starts with the agents waiting and fills in as the stream delivers, saying in words where things stand", async () => {
    signedIn("guest");
    page();
    await screen.findByText("Connecting…");
    Sock.all[0].open();
    expect(Sock.all[0].url).toMatch(/\/ai\/tasks\/task-1\/stream\?token=tok$/);
    Sock.all[0].send(change("WAITING", 0));
    expect(screen.getByRole("status")).toHaveTextContent("Waiting to start");
    expect(screen.getAllByText("Waiting")).toHaveLength(6);
    Sock.all[0].send(change("IN_DEBATE", 3));
    Sock.all[0].send(DEBATE[1]);
    expect(screen.getByRole("status")).toHaveTextContent("The agents are debating");
    expect(para("Prefers property-0001, 82% sure")).toBeInTheDocument();
    expect(screen.getAllByText("Completed")).toHaveLength(1);
    const agentRows = within(screen.getByRole("region", { name: "The agents" })).getAllByRole("listitem");
    Sock.all[0].send(DEBATE[3]);
    expect(within(agentRows[2]).getByText("Processing")).toBeInTheDocument();
    Sock.all[0].send(DEBATE[5]);
    expect(within(agentRows[2]).getByText("Completed")).toBeInTheDocument();
    for (const m of DEBATE.slice(2)) Sock.all[0].send(m);
    Sock.all[0].send(change("AWAITING_APPROVAL", 11));
    expect(screen.getByRole("status")).toHaveTextContent("A recommendation is ready");
    expect(screen.getByRole("heading", { name: "The recommendation" })).toBeInTheDocument();
  });

  it("announces a change through the page's single status line, and nowhere else", async () => {
    signedIn("guest");
    page();
    await screen.findByText("Connecting…");
    Sock.all[0].open();
    Sock.all[0].send(change("WAITING", 0));
    expect(screen.getByRole("status")).not.toHaveTextContent("has finished"); // opening the page says nothing about the past
    Sock.all[0].send(change("IN_DEBATE", 3));
    Sock.all[0].send(DEBATE[1]);
    expect(screen.getByRole("status")).toHaveTextContent("The agents are debating");
    expect(screen.getByRole("status")).toHaveTextContent("Matcher has finished.");
    Sock.all[0].send(DEBATE[3]);
    expect(screen.getByRole("status")).toHaveTextContent("A challenge was raised for Risk checker.");
    expect(screen.getAllByRole("status")).toHaveLength(1);
    expect(document.querySelector("[aria-live]")).toBeNull(); // no whole section is a live region
    Sock.all[0].send(DEBATE[3]); // the same message again (a reconnect replay): nothing new to say
    expect(screen.getByRole("status")).toHaveTextContent("A challenge was raised for Risk checker.");
  });

  it("tells the guest when the connection drops, and that nothing will be missed", async () => {
    signedIn("guest");
    page();
    await screen.findByText("Connecting…");
    Sock.all[0].open();
    Sock.all[0].send(change("IN_DEBATE", 3));
    Sock.all[0].end(1006);
    expect(screen.getByText(/Reconnecting, nothing will be missed/)).toBeInTheDocument();
    expect(screen.getByText("The agents are debating")).toBeInTheDocument(); // what was shown stays
  });

  it.each([[4404, "We can't find that request"], [4401, "Please sign in again"]])("close code %i shows its own page", async (code, title) => {
    signedIn("guest");
    page();
    await screen.findByText("Connecting…");
    Sock.all[0].open();
    Sock.all[0].end(code);
    expect(await screen.findByRole("heading", { name: title })).toBeInTheDocument();
  });

  it("is for guests: a host gets the guest-only page and no connection is made", async () => {
    signedIn("host");
    page();
    expect(await screen.findByText("This page is for guests")).toBeInTheDocument();
    expect(Sock.all).toHaveLength(0);
  });
});
