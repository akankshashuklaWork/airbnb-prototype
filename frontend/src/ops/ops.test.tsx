import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { PlanPanel } from "../assistant/PlanPanel";
import { AiDashboard } from "./AiDashboard";
import { PlatformDashboard, TraceExplorer } from "./OpsPages";

const platform = {
  window_minutes: 60, events_by_topic: { "booking.requested": 4, "property.viewed": 6 },
  throughput_per_min: [{ minute: "2027-01-01T12:00:00Z", count: 3 }, { minute: "2027-01-01T12:01:00Z", count: 7 }],
  retry_count: 2, rejected_envelopes: 10, avg_workflow_latency_ms: 12.5,
  consumer_lag: [{ group: "booking-worker", topic: "booking.requested", lag: 3 }], dlq_count: 1, kafka_available: true,
};
const ai = {
  window_days: 7, agent_timeline: [{ agent: "matcher", event_type: "debate.round.0.opinion", n: 3, median_seconds: 0.4, max_seconds: 0.9 }],
  disagreement_size: { challenged_debates: 2, avg_distinct_top1: 2, avg_score: 0.5 }, challenge_count: 8,
  votes: { KEEP: 5, SWITCH: 2, ABSTAIN: 1 }, dissent_rate: 0.25, precision_at_10: null, recall_at_10: null,
  approval_categories: { decisions: { APPROVED_AS_IS: 3, EDITED: 1, REJECTED: 1 }, rejection_reasons: { WRONG_PROPERTY: 1 } },
};
const trace = {
  trace_id: "trace-abc-123", count: 2, timeline: [
    { source: "event_log", timestamp: "2027-01-01T12:00:00.000Z", event_type: "booking.requested", topic: "booking.requested" },
    { source: "step_log", timestamp: "2027-01-01T12:00:00.050Z", event_type: "booking.requested", service: "booking-worker", status: "PROCESSED", latency_ms: 41.2, error: null },
  ],
};
let calls: string[] = [];
function api(routes: Record<string, () => { status?: number; body: unknown }>) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (path: string) => {
    calls.push(path);
    const key = Object.keys(routes).find(prefix => path.startsWith(prefix));
    const out = key ? routes[key]() : { status: 404, body: { error: { code: "NOT_FOUND", message: "nope" } } };
    return new Response(JSON.stringify(out.body), { status: out.status ?? 200 });
  }));
}
const ok = (data: unknown) => ({ body: { data } });
const mount = (path: string) => render(<AuthProvider><MemoryRouter initialEntries={[path]}><Routes>
  <Route path="/ops/platform" element={<PlatformDashboard />} />
  <Route path="/ops/ai" element={<AiDashboard />} />
  <Route path="/ops/trace" element={<TraceExplorer />} />
  <Route path="/ops/trace/:traceId" element={<TraceExplorer />} />
  <Route path="/task" element={<PlanPanel taskId="task-1" />} />
</Routes></MemoryRouter></AuthProvider>);

beforeEach(() => {
  sessionStorage.clear();
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: "host-1", role: "host" } }));
});

it("shows the platform numbers and consumer lag", async () => {
  api({ "/analytics/platform": () => ok(platform) });
  mount("/ops/platform");
  expect(await screen.findByText("Rejected envelopes")).toBeInTheDocument();
  expect(screen.getByText("Rejected envelopes").nextElementSibling).toHaveTextContent("10");
  expect(screen.getByText("12.5 ms")).toBeInTheDocument();
  expect(screen.getByText("booking-worker")).toBeInTheDocument();
  expect(calls[0]).toBe("/analytics/platform?minutes=60");
  await userEvent.selectOptions(screen.getByLabelText("Time window"), "240");
  await waitFor(() => expect(calls.at(-1)).toBe("/analytics/platform?minutes=240"));
});

it("says Kafka is unavailable instead of showing zero", async () => {
  api({ "/analytics/platform": () => ok({ ...platform, consumer_lag: null, dlq_count: null, kafka_available: false }) });
  mount("/ops/platform");
  expect(await screen.findAllByText("Kafka unavailable")).toHaveLength(2);
  expect(screen.getByText("Kafka could not be read, so lag is not shown.")).toBeInTheDocument();
});

it("shows the AI numbers and says when no benchmark run exists", async () => {
  api({ "/analytics/ai": () => ok(ai) });
  mount("/ops/ai");
  expect(await screen.findByRole("heading", { name: "Debate summary" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Debate summary" })).toHaveTextContent("Dissent rate25%");
  expect(screen.getAllByText("No evaluation run recorded")).toHaveLength(2);
  expect(calls[0]).toBe("/analytics/ai?days=7");
});

it("reports an outage with retry", async () => {
  api({ "/analytics/ai": () => ({ status: 503, body: { error: { code: "DATABASE_UNAVAILABLE", message: "AI data store unavailable" } } }) });
  mount("/ops/ai");
  expect(await screen.findByText("AI data store unavailable")).toBeInTheDocument();
  api({ "/analytics/ai": () => ok(ai) });
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("heading", { name: "Debate summary" })).toBeInTheDocument();
});

it("finds a trace by its ID and lists every step in order", async () => {
  api({ "/analytics/trace/": () => ok(trace) });
  mount("/ops/trace");
  expect(screen.getByText("Enter a trace ID")).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Trace ID"), "bad id!");
  await userEvent.click(screen.getByRole("button", { name: "Show trace" }));
  expect(screen.getByText("Enter a trace ID, for example trace-1234.")).toBeInTheDocument();
  expect(calls).toEqual([]);
  expect(screen.getByLabelText("Trace ID")).toHaveFocus();
  await userEvent.clear(screen.getByLabelText("Trace ID"));
  await userEvent.type(screen.getByLabelText("Trace ID"), "trace-abc-123");
  await userEvent.click(screen.getByRole("button", { name: "Show trace" }));
  expect(await screen.findByText("2 recorded steps")).toBeInTheDocument();
  expect(calls).toEqual(["/analytics/trace/trace-abc-123"]);
  const rows = screen.getAllByRole("row");
  expect(rows[1]).toHaveTextContent("Kafka event");
  expect(rows[2]).toHaveTextContent("booking-worker");
  expect(rows[2]).toHaveTextContent("41.2 ms");
  await userEvent.tab();
  expect(screen.getByRole("region", { name: "Trace timeline table" })).toHaveFocus();
});

it("says when nothing was recorded for a trace", async () => {
  api({ "/analytics/trace/": () => ok({ trace_id: "trace-none", count: 0, timeline: [] }) });
  mount("/ops/trace/trace-none");
  expect(await screen.findByRole("heading", { level: 2, name: "Nothing recorded for this trace" })).toBeInTheDocument();
});

it("shows the plan steps and links the trace from the task page", async () => {
  api({ "/ai/tasks/": () => ok({ trace_id: "trace-t-1", state: "AWAITING_APPROVAL", plan: { plan_id: "plan-1", status: "COMPLETED", steps: [
    { step_id: 1, name: "Read dates and requirements", agent: "parser", expected_output: "x", status: "DONE" },
    { step_id: 5, name: "Challenges and responses and votes", agent: "chair+agents+auditor", expected_output: "y", status: "SKIPPED" },
  ] } }) });
  mount("/task");
  expect(await screen.findByText("Plan ID: plan-1")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "trace-t-1" })).toHaveAttribute("href", "/ops/trace/trace-t-1");
  expect(screen.getByText("Done")).toBeInTheDocument();
  expect(screen.getByText("Skipped")).toBeInTheDocument();
  expect(calls).toEqual(["/ai/tasks/task-1"]);
});

it("has no accessibility violations on the three pages", async () => {
  for (const [path, routes, text] of [
    ["/ops/platform", { "/analytics/platform": () => ok(platform) }, "Rejected envelopes"],
    ["/ops/ai", { "/analytics/ai": () => ok(ai) }, "Debate summary"],
    ["/ops/trace/trace-abc-123", { "/analytics/trace/": () => ok(trace) }, "2 recorded steps"],
  ] as const) {
    api(routes as never);
    const view = mount(path);
    await screen.findByText(text);
    expect((await axe(view.container)).violations).toEqual([]);
    view.unmount();
  }
});

it("keeps the last numbers when a later refresh fails", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let fail = false;
  api({ "/analytics/platform": () => fail ? { status: 503, body: { error: { code: "DATABASE_UNAVAILABLE", message: "Platform data store unavailable" } } } : ok(platform) });
  mount("/ops/platform");
  expect(await screen.findByText("Rejected envelopes")).toBeInTheDocument();
  fail = true;
  await vi.advanceTimersByTimeAsync(5100);
  expect(await screen.findByText(/latest refresh failed/)).toBeInTheDocument();
  expect(screen.getByText("Rejected envelopes")).toBeInTheDocument();
  vi.useRealTimers();
});
