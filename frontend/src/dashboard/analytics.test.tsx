import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { GuestActivity, HostActivity } from "./ActivityAnalytics";
const guest = {
  bookings_by_day: [{ date: "2026-11-27", count: 2 }],
  reservation_status_summary: { PENDING: 1, CONFIRMED: 2, DECLINED: 0, REJECTED: 0, CANCELLED: 1, EXPIRED: 0 },
  saved_activity: [{ date: "2026-11-27", saved: 3, unsaved: 1 }], avg_match_score: null,
  recommendation_approvals: { APPROVED_AS_IS: 2, EDITED: 1, REJECTED: 0 },
};
function mount(role: "guest" | "host" = "guest") {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));
  return render(<AuthProvider><MemoryRouter>{role === "guest" ? <GuestActivity guestId="guest-1" /> : <HostActivity hostId="host-1" />}</MemoryRouter></AuthProvider>);
}
const respond = (data: unknown) => new Response(JSON.stringify({ data }));
beforeEach(() => { sessionStorage.clear(); });
afterEach(() => { vi.useRealTimers(); });
it("shows real guest metrics and keeps absent match scores distinct from zero", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => respond(guest)));
  mount();
  expect(await screen.findByText("No observed match scores")).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Recommendation activity" })).toHaveTextContent("Accepted as suggested2");
  const bookings = within(screen.getByRole("figure", { name: /Bookings by day/ }));
  fireEvent.click(bookings.getByRole("button", { name: "Show table" }));
  expect(bookings.getByRole("rowheader", { name: "2026-11-27" }).closest("tr")).toHaveTextContent("2");
  expect(fetch).toHaveBeenCalledWith("/analytics/guest/dashboard?guest_id=guest-1&days=30", expect.objectContaining({ method: "GET" }));
});
it("polls without overlap, stops hidden/unmounted and reloads the chosen window", async () => {
  vi.useFakeTimers();
  let resolve!: (response: Response) => void;
  const fetcher = vi.fn((_path: string, _options: RequestInit) => new Promise<Response>(done => { resolve = done; }));
  vi.stubGlobal("fetch", fetcher);
  const view = mount();
  await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
  expect(fetcher).toHaveBeenCalledTimes(1);
  await act(async () => { resolve(respond(guest)); });
  await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
  expect(fetcher).toHaveBeenCalledTimes(2);
  Object.defineProperty(document, "visibilityState", { configurable: true, value: "hidden" });
  fireEvent(document, new Event("visibilitychange"));
  await act(async () => { resolve(respond(guest)); await vi.advanceTimersByTimeAsync(2000); });
  expect(fetcher).toHaveBeenCalledTimes(2);
  Object.defineProperty(document, "visibilityState", { configurable: true, value: "visible" });
  fireEvent(document, new Event("visibilitychange"));
  expect(fetcher).toHaveBeenCalledTimes(3);
  fireEvent.change(screen.getByLabelText("Activity period"), { target: { value: "7" } });
  expect(fetcher.mock.calls.at(-1)?.[0]).toContain("days=7");
  const signal = fetcher.mock.calls.at(-1)![1].signal!;
  view.unmount(); expect(signal.aborted).toBe(true);
});
it("shows an error and lets the guest retry without inventing empty metrics", async () => {
  let broken = true;
  vi.stubGlobal("fetch", vi.fn(async () => broken ? new Response(JSON.stringify({ error: { message: "Bookings unavailable" } }), { status: 503 }) : respond(guest)));
  mount();
  expect(await screen.findByText("Bookings unavailable")).toBeInTheDocument();
  expect(screen.queryByRole("group", { name: "Bookings by day" })).not.toBeInTheDocument();
  broken = false; fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("No observed match scores")).toBeInTheDocument();
});
it("shows all host measures with definitions and blank daily ratings", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => respond({
    funnel: { views: 0, saves: 2, requests: 3, approved: 2, conversion: { view_to_request: null, request_to_approved: 2/3 } },
    occupancy_rate: 0.25, avg_nightly_price: 120, revenue_trend: [{ date: "2026-11-27", amount: 240 }],
    cancellations: { count: 1, rate: 0.2 }, rating_trend: [{ date: "2026-11-27", avg: null }], response_time: { avg_minutes: 10, p50_minutes: 8 },
  })));
  mount("host");
  expect(await screen.findByText("$120")).toBeInTheDocument();
  expect(screen.getByText("25%")).toBeInTheDocument();
  expect(screen.getByText("10 min")).toBeInTheDocument();
  expect(screen.getByText("8 min")).toBeInTheDocument();
  expect(screen.getByText(/Includes draft and inactive listings/)).toBeInTheDocument();
  const ratings = within(screen.getByRole("figure", { name: /Review ratings/ }));
  fireEvent.click(ratings.getByRole("button", { name: "Show table" }));
  expect(ratings.getByRole("table")).toHaveTextContent("No observation");
});
