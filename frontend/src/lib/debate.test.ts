import { describe, expect, it } from "vitest";
import { buildDebate, type StateChange, type StreamMessage } from "./debate";

let n = 0;
const msg = (event_type: string, sec: number, payload: object = {}, seq: number | null = ++n): StreamMessage => ({
  seq, type: event_type === "ai.results.final" ? "final" : event_type === "ai.results.explained" ? "explained" : "debate_message",
  event_type, agent: "x", timestamp: new Date(Date.UTC(2026, 10, 24, 12, 0, sec)).toISOString(), payload,
});
const change = (state: string, sec: number): StateChange => ({ type: "state_change", state, at: new Date(Date.UTC(2026, 10, 24, 12, 0, sec)).toISOString() });

const WHOLE = () => [
  msg("ai.requests.parsed", 1, { requirements: { city: "San Jose" } }),
  msg("debate.round.0.opinion", 3, { agent: "matcher", top1: "p1", confidence: 0.8, reasons: ["cheap"], agent_version: "m-v1" }),
  msg("debate.round.0.opinion", 4, { agent: "risk", top1: "p2", confidence: 0.6, reasons: ["safe"] }),
  msg("debate.round.1.challenge", 6, { challenge_id: "c1", to_agent: "risk", kind: "DISAGREEMENT", question: "why p2?", subject_property_id: "p2", rival_property_id: "p1", disagreement: { score: 0.5 } }),
  msg("debate.round.2.response", 7, { challenge_id: "c1", agent: "risk", answer: "cleaner" }),
  msg("debate.round.2.vote", 8, { agent: "matcher", vote: "SWITCH", chosen_property_id: "p2", reason: "safer" }),
  msg("debate.round.2.vote", 9, { agent: "auditor", vote: "ABSTAIN", reason: "no evidence" }),
  msg("ai.results.final", 11, { recommended_property_id: "p2", outcome: "RESOLVED_BY_RULE", missing_agents: ["value"], dissent: [] }),
  msg("ai.results.explained", 12, { explanation_text: "because" }),
];

describe("buildDebate", () => {
  it("shows every part of a whole debate", () => {
    const d = buildDebate(WHOLE(), [change("WAITING", 0), change("IN_DEBATE", 3), change("AWAITING_APPROVAL", 11)]);
    expect(d.taskState).toBe("AWAITING_APPROVAL");
    expect(d.requirements).toEqual({ city: "San Jose" });
    expect(d.opinions.map((o) => [o.agent, o.top1, o.confidence])).toEqual([["matcher", "p1", 0.8], ["risk", "p2", 0.6]]);
    expect(d.challenges[0]).toMatchObject({ id: "c1", to: "risk", kind: "DISAGREEMENT", subject: "p2", rival: "p1", score: 0.5 });
    expect(d.responses[0]).toMatchObject({ challengeId: "c1", agent: "risk", answer: "cleaner" });
    expect(d.votes.map((v) => [v.agent, v.vote])).toEqual([["matcher", "SWITCH"], ["auditor", "ABSTAIN"]]);
    expect(d.final.outcome).toBe("RESOLVED_BY_RULE");
    expect(d.explained.explanation_text).toBe("because");
  });

  it("retains parser warnings from the stream", () => {
    const d = buildDebate(
      [msg("ai.requests.parsed", 1, { requirements: { city: null, guests: null }, warnings: ["Add a city."] })],
      [],
    );
    expect(d.warnings).toEqual(["Add a city."]);
  });

  it("marks agents by what they sent, and a missing agent in the final result as timed out", () => {
    const { agents } = buildDebate(WHOLE(), []);
    expect(agents).toEqual({ parser: "COMPLETED", matcher: "COMPLETED", risk: "COMPLETED", value: "TIMED_OUT", auditor: "COMPLETED", chair: "COMPLETED" });
  });

  it("recognizes missing agents in the API contract object shape", () => {
    const d = buildDebate([
      msg("ai.results.final", 10, { missing_agents: [{ agent: "risk", reason: "no response before the deadline" }] }),
    ], []);
    expect(d.agents.risk).toBe("TIMED_OUT");
  });

  it("keeps challenged agents processing until all of their challenge responses arrive", () => {
    const messages = [
      msg("debate.round.0.opinion", 3, { agent: "risk", top1: "p2", confidence: 0.6, reasons: [] }),
      msg("debate.round.1.challenge", 4, { challenge_id: "c1", to_agent: "risk" }),
      msg("debate.round.1.challenge", 5, { challenge_id: "c2", to_agent: "risk" }),
      msg("debate.round.2.response", 6, { challenge_id: "c1", agent: "risk", answer: "first" }),
    ];
    expect(buildDebate(messages, []).agents.risk).toBe("PROCESSING");
    expect(buildDebate([...messages, msg("debate.round.2.response", 7, { challenge_id: "c2", agent: "risk", answer: "second" })], []).agents.risk).toBe("COMPLETED");
  });

  it("closes challenged agents as timed out or failed when the task ends", () => {
    const messages = [
      msg("debate.round.0.opinion", 3, { agent: "risk", top1: "p2", confidence: 0.6, reasons: [] }),
      msg("debate.round.1.challenge", 4, { challenge_id: "c1", to_agent: "risk" }),
      msg("ai.results.final", 10, { missing_agents: ["risk"] }),
    ];
    expect(buildDebate(messages, [change("IN_DEBATE", 3), change("AWAITING_APPROVAL", 10)]).agents.risk).toBe("TIMED_OUT");
    expect(buildDebate(messages.slice(0, 2), [change("IN_DEBATE", 3), change("FAILED", 60)]).agents.risk).toBe("FAILED");
  });

  it("an agent that has said nothing is waiting", () => {
    expect(buildDebate([], []).agents).toEqual({ parser: "WAITING", matcher: "WAITING", risk: "WAITING", value: "WAITING", auditor: "WAITING", chair: "WAITING" });
    expect(buildDebate([], []).taskState).toBeNull();
  });

  it("a timed-out or failed task shows its silent agents that way, and keeps those that answered", () => {
    const one = [msg("debate.round.0.opinion", 3, { agent: "matcher", top1: "p1", confidence: 0.5, reasons: [] })];
    expect(buildDebate(one, [change("TIMED_OUT", 60)]).agents).toMatchObject({ matcher: "COMPLETED", risk: "TIMED_OUT", chair: "TIMED_OUT" });
    expect(buildDebate(one, [change("FAILED", 60)]).agents).toMatchObject({ matcher: "COMPLETED", risk: "FAILED" });
  });

  it("goes by when things were sent, not the order they arrived in", () => {
    const [parsed, op1, op2, ch] = WHOLE();
    const d = buildDebate([ch, op2, op1, parsed], [change("IN_DEBATE", 3), change("WAITING", 0)]);
    expect(d.opinions.map((o) => o.agent)).toEqual(["matcher", "risk"]);
    expect(d.history.map((h) => h.state)).toEqual(["WAITING", "IN_DEBATE"]);
    expect(d.taskState).toBe("IN_DEBATE");
  });

  it("drops a message it already holds (a reconnect replays everything) and shows each once", () => {
    const all = WHOLE();
    const d = buildDebate([...all, ...all], [change("WAITING", 0), change("WAITING", 0)]);
    expect(d.opinions).toHaveLength(2);
    expect(d.votes).toHaveLength(2);
    expect(d.history).toHaveLength(1);
  });

  it("ignores messages it does not know and survives missing fields", () => {
    const d = buildDebate([msg("something.else", 1, { x: 1 }), msg("debate.round.0.opinion", 2, {})], []);
    expect(d.opinions).toHaveLength(1);
    expect(d.opinions[0].reasons).toEqual([]);
    expect(d.opinions[0].ranking).toEqual([]);
  });

  it("keeps only valid matcher ranking scores for recommendation comparison", () => {
    const d = buildDebate([msg("debate.round.0.opinion", 2, {
      agent: "matcher",
      ranking: [
        { property_id: "p1", score: 0.82 },
        { property_id: "p2", score: 1 },
        { property_id: "p3", score: -0.1 },
        { property_id: "p4", score: "0.5" },
        { score: 0.4 },
      ],
    })], []);
    expect(d.opinions[0].ranking).toEqual([{ propertyId: "p1", score: 0.82 }, { propertyId: "p2", score: 1 }]);
  });

  it("keeps the guest's decision when there is one", () => {
    const d = buildDebate([msg("ai.results.approval", 20, { decision: "EDITED", edited_text: "x" })], []);
    expect(d.approval.decision).toBe("EDITED");
  });
});
