import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { configureAxe } from "vitest-axe";
import { configureApi } from "../lib/api";
import { buildDebate, type StateChange, type StreamMessage } from "../lib/debate";
import { Verdict } from "./DebateView";

const axe = configureAxe({ rules: { region: { enabled: false } } });
let sequence = 0;

const at = (second: number) => new Date(Date.UTC(2026, 10, 28, 12, 0, second)).toISOString();
const msg = (event_type: string, second: number, payload: object): StreamMessage => ({
  seq: ++sequence,
  type: event_type === "ai.results.final" ? "final" : event_type === "ai.results.explained" ? "explained" : "debate_message",
  event_type,
  agent: "test",
  timestamp: at(second),
  payload,
});
const change = (state: string, second: number): StateChange => ({ type: "state_change", state, at: at(second) });

function debate(state = "AWAITING_APPROVAL", noMatch = false, approval = false) {
  const messages = [
    msg("debate.round.0.opinion", 1, {
      agent: "matcher",
      top1: "property-1",
      confidence: 0.9,
      reasons: ["close to transit"],
      ranking: [{ property_id: "property-1", score: 0.88 }, { property_id: "property-2", score: 0.73 }],
    }),
    msg("debate.round.1.challenge", 2, {
      challenge_id: "audit-1",
      to_agent: "auditor",
      kind: "AUDIT",
      question: "Was the ranking fair?",
      subject_property_id: "property-1",
    }),
    msg("debate.round.2.vote", 3, { agent: "auditor", vote: "KEEP", reason: "No constraint was overlooked" }),
    msg("ai.results.final", 4, {
      recommended_property_id: noMatch ? null : "property-1",
      runner_up_property_id: "property-2",
      confidence: 0.86,
      outcome: noMatch ? "NO_MATCH" : "CONSENSUS",
      rationale: ["Close to transit"],
      risks: ["Limited parking"],
      dissent: [],
      missing_agents: [],
      limitations: [],
    }),
    msg("ai.results.explained", 5, {
      explanation_text: "This option is close to transit.",
      evidence_facts: [{ fact: "Transit stop is 300 m away", source_ref: "property-1:transit" }],
    }),
  ];
  if (approval) messages.push(msg("ai.results.approval", 6, { decision: "APPROVED_AS_IS" }));
  return buildDebate(messages, [change(state, approval ? 6 : 4)]);
}

function response(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status });
}

beforeEach(() => {
  sequence = 0;
  sessionStorage.clear();
  configureApi({ getToken: () => "guest-token", onUnauthorized: vi.fn() });
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(200, { data: { approval_id: "approval-1" } })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  configureApi({ getToken: () => null, onUnauthorized: () => undefined });
});

describe("recommendation decision card", () => {
  it("shows candidate scores, the auditor result, evidence separately from explanation, and accessible actions", async () => {
    const { container } = render(<Verdict debate={debate()} taskId="task-1" />);
    expect(screen.getByText("Matcher score: 88%")).toBeInTheDocument();
    expect(screen.getByText("Matcher score: 73%")).toBeInTheDocument();
    expect(screen.getByText("Auditor vote: Keep the leader")).toBeInTheDocument();
    expect(screen.getByText("No constraint was overlooked")).toBeInTheDocument();
    expect(screen.getByText("Transit stop is 300 m away")).toBeInTheDocument();
    expect(screen.getByText("This explanation is generated text, not a measured fact.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve recommendation" })).toBeInTheDocument();
    expect((await axe(container)).violations).toEqual([]);
  });

  it("records approval with an idempotency key and shows the streamed confirmation", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    const view = render(<Verdict debate={debate()} taskId="task-1" />);
    await user.click(screen.getByRole("button", { name: "Approve recommendation" }));
    expect(await screen.findByText("Your decision was submitted and is waiting to be recorded.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "The recommendation" })).toHaveFocus();
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/ai/tasks/task-1/approve");
    expect(init?.body).toBe("{}");
    const key = new Headers(init?.headers).get("Idempotency-Key");
    expect(key).toMatch(/^[0-9a-f-]{36}$/);
    expect(sessionStorage.getItem("airbnb-prototype.ai-decision.task-1")).toContain(key);

    view.rerender(<Verdict debate={debate("COMPLETED", false, true)} taskId="task-1" />);
    expect(screen.getByText("You approved it.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "The recommendation" })).toHaveFocus();
    await waitFor(() => expect(sessionStorage.getItem("airbnb-prototype.ai-decision.task-1")).toBeNull());
  });

  it("requires a rejection category and written reason before submitting", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    render(<Verdict debate={debate()} taskId="task-2" />);
    await user.click(screen.getByRole("button", { name: "Reject recommendation" }));
    await user.click(screen.getByRole("button", { name: "Submit rejection" }));
    expect(screen.getByText("Choose a reason category.")).toBeInTheDocument();
    expect(screen.getByLabelText("Reason category")).toHaveFocus();
    expect(fetchMock).not.toHaveBeenCalled();

    await user.selectOptions(screen.getByLabelText("Reason category"), "MISSED_CONSTRAINT");
    await user.click(screen.getByRole("button", { name: "Submit rejection" }));
    expect(screen.getByText("Enter a reason for rejecting this recommendation.")).toBeInTheDocument();
    expect(screen.getByLabelText("Tell us why you are rejecting this recommendation")).toHaveFocus();
    expect(fetchMock).not.toHaveBeenCalled();
    await user.type(screen.getByLabelText("Tell us why you are rejecting this recommendation"), "There is no parking");
    await user.click(screen.getByRole("button", { name: "Submit rejection" }));
    expect(await screen.findByText("Your decision was submitted and is waiting to be recorded.")).toBeInTheDocument();
    expect(fetchMock.mock.calls[0][0]).toBe("/ai/tasks/task-2/reject");
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual({
      reason_category: "MISSED_CONSTRAINT",
      reason: "There is no parking",
    });
  });

  it("submits edited text and includes an optional edit reason only when provided", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    render(<Verdict debate={debate()} taskId="task-3" />);
    await user.click(screen.getByRole("button", { name: "Edit recommendation" }));
    await user.type(screen.getByLabelText("Your edited recommendation"), "Choose a ground-floor unit");
    await user.click(screen.getByRole("button", { name: "Submit edited recommendation" }));
    expect(await screen.findByText("Your decision was submitted and is waiting to be recorded.")).toBeInTheDocument();
    expect(fetchMock.mock.calls[0][0]).toBe("/ai/tasks/task-3/approve");
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual({ edited_text: "Choose a ground-floor unit" });
  });

  it.each([
    ["Edit recommendation", "Your edited recommendation"],
    ["Reject recommendation", "Reason category"],
  ])("keeps keyboard focus through opening and canceling %s", async (action, field) => {
    const user = userEvent.setup();
    render(<Verdict debate={debate()} taskId="task-focus" />);
    screen.getByRole("button", { name: action }).focus();
    await user.keyboard("{Enter}");
    expect(screen.getByLabelText(field)).toHaveFocus();
    screen.getByRole("button", { name: "Cancel" }).focus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("button", { name: action })).toHaveFocus();
  });

  it("focuses the missing edit when validation fails", async () => {
    const user = userEvent.setup();
    render(<Verdict debate={debate()} taskId="task-edit-focus" />);
    await user.click(screen.getByRole("button", { name: "Edit recommendation" }));
    await user.click(screen.getByRole("button", { name: "Submit edited recommendation" }));
    expect(screen.getByLabelText("Your edited recommendation")).toHaveFocus();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("retries an uncertain submission with the exact same body and key", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response(503, { error: { code: "DEPENDENCY_UNAVAILABLE", message: "Temporary outage" } }))
      .mockResolvedValueOnce(response(200, { data: { approval_id: "approval-1" } }));
    vi.stubGlobal("fetch", fetchMock);
    render(<Verdict debate={debate()} taskId="task-4" />);
    await user.click(screen.getByRole("button", { name: "Approve recommendation" }));
    expect(await screen.findByText("Temporary outage")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry decision" }));
    expect(await screen.findByText("Your decision was submitted and is waiting to be recorded.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[1][1]?.body).toBe(fetchMock.mock.calls[0][1]?.body);
    expect(new Headers(fetchMock.mock.calls[1][1]?.headers).get("Idempotency-Key"))
      .toBe(new Headers(fetchMock.mock.calls[0][1]?.headers).get("Idempotency-Key"));
  });

  it("does not offer decisions for no-match results or tasks outside approval", () => {
    const noMatch = render(<Verdict debate={debate("AWAITING_APPROVAL", true)} taskId="task-5" />);
    expect(screen.queryByRole("button", { name: "Approve recommendation" })).not.toBeInTheDocument();
    noMatch.unmount();
    render(<Verdict debate={debate("COMPLETED")} taskId="task-6" />);
    expect(screen.queryByRole("button", { name: "Approve recommendation" })).not.toBeInTheDocument();
  });

  it("explains storage failure and sends no decision when safe retry cannot be saved", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.mocked(fetch);
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("Storage full"); });
    render(<Verdict debate={debate()} taskId="task-7" />);
    await user.click(screen.getByRole("button", { name: "Approve recommendation" }));
    expect(await screen.findByText(/could not save this decision for safe retry/)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
