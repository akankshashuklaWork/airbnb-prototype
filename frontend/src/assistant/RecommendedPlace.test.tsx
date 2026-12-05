import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import { buildDebate, type StreamMessage } from "../lib/debate";
import { Rounds, Verdict } from "./DebateView";
import { PropertyTitleProvider, recommendedPlaceHref } from "./RecommendedPlace";

let sequence = 0;
const msg = (event_type: string, payload: object): StreamMessage => ({
  seq: ++sequence,
  type: event_type === "ai.results.final" ? "final" : "debate_message",
  event_type,
  agent: "test",
  timestamp: new Date(Date.UTC(2026, 10, 28, 12, 0, sequence)).toISOString(),
  payload,
});

function approvedDebate(decision: string, requirements: object) {
  sequence = 0;
  return buildDebate([
    msg("ai.requests.parsed", { requirements }),
    msg("ai.results.final", {
      recommended_property_id: "property-1", runner_up_property_id: "property-2", confidence: 0.8, outcome: "CONSENSUS",
      rationale: [], risks: [], dissent: [], missing_agents: [], limitations: [],
    }),
    msg("ai.results.approval", { decision }),
  ], [{ type: "state_change", state: "COMPLETED", at: new Date(Date.UTC(2026, 10, 28, 12, 1)).toISOString() }]);
}

const titles: Record<string, string> = { "property-1": "Garden studio near Japantown", "property-2": "Bright loft downtown" };
const lookup = async (id: string) => titles[id] ?? null;

afterEach(cleanup);

describe("after the guest approves a recommendation", () => {
  it("shows the listing names instead of ids and links to the place with the understood dates", async () => {
    const requirements = { city: "San Jose", guests: 2, check_in: "2026-12-10", check_out: "2026-12-12" };
    render(
      <MemoryRouter>
        <PropertyTitleProvider lookup={lookup}><Verdict debate={approvedDebate("APPROVED_AS_IS", requirements)} taskId="task-1" /></PropertyTitleProvider>
      </MemoryRouter>,
    );
    expect(await screen.findAllByText("Garden studio near Japantown")).not.toHaveLength(0);
    expect(screen.getByText("Bright loft downtown")).toBeInTheDocument();
    expect(screen.queryByText("property-1")).not.toBeInTheDocument();
    const link = screen.getByRole("link", { name: "View and book this place" });
    expect(link).toHaveAttribute("href", "/property/property-1?check_in=2026-12-10&check_out=2026-12-12&guests=2");
  });

  it("asks the guest to choose dates when none were understood, and offers no link after a rejection", () => {
    const { unmount } = render(<Verdict debate={approvedDebate("EDITED", { city: "San Jose" })} taskId="task-1" />);
    expect(screen.getByRole("link", { name: "View this place and choose dates" })).toHaveAttribute("href", "/property/property-1");
    expect(screen.getAllByText("property-1").length).toBeGreaterThan(0);
    unmount();
    render(<Verdict debate={approvedDebate("REJECTED", { city: "San Jose" })} taskId="task-1" />);
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("builds the property link without empty parameters", () => {
    expect(recommendedPlaceHref("p 1", { guests: "x" })).toBe("/property/p%201");
  });
});

describe("debate rounds", () => {
  const A = "property-ed510370-ca0e-4a56-8c0b-18ba9df3e124";
  const B = "property-429c73fc-1997-4cbf-be0b-0edd5e426df2";
  const names: Record<string, string> = { [A]: "Japantown condo with garage parking", [B]: "Willow Glen house" };

  it("name each place in opinions, challenges, answers and votes, and look each one up once", async () => {
    sequence = 0;
    const debate = buildDebate([
      msg("debate.round.0.opinion", { agent: "risk", top1: B, confidence: 0.4, reasons: [`No risk thresholds were triggered for ${B}.`] }),
      msg("debate.round.1.challenge", { challenge_id: "c1", to_agent: "risk", kind: "DISAGREEMENT", subject_property_id: A, rival_property_id: B,
        question: `Explain why your top choice ${B} differs from the leader ${A}.` }),
      msg("debate.round.2.response", { challenge_id: "c1", agent: "risk", answer: `Kept ${A} because the thresholds were not met.` }),
      msg("debate.round.2.vote", { agent: "risk", vote: "KEEP", chosen_property_id: A, reason: `Kept ${A}.` }),
    ], []);
    const asked: string[] = [];
    const counted = async (id: string) => { asked.push(id); return names[id] ?? null; };
    const { container } = render(<PropertyTitleProvider lookup={counted}><Rounds debate={debate} /></PropertyTitleProvider>);
    expect(await screen.findByText(/Explain why your top choice Willow Glen house differs from the leader Japantown condo with garage parking\./)).toBeInTheDocument();
    expect(screen.getByText(/Kept Japantown condo with garage parking because/)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/property-[0-9a-f]{8}-/);
    expect([...asked].sort()).toEqual([B, A].sort());
  });

  it("keep the id when no listing name is found", async () => {
    sequence = 0;
    const debate = buildDebate([msg("debate.round.0.opinion", { agent: "matcher", top1: A, confidence: 0.9, reasons: [] })], []);
    render(<PropertyTitleProvider lookup={async () => null}><Rounds debate={debate} /></PropertyTitleProvider>);
    expect(await screen.findByText(A)).toBeInTheDocument();
  });
});
