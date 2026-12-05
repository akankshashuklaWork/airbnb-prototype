import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import { buildDebate, type StreamMessage } from "../lib/debate";
import { Verdict } from "./DebateView";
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
