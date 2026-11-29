import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "../auth/AuthContext";
import { fail, log, ok, server } from "../test/helpers";
import { GuestDashboard } from "./GuestDashboard";

const reservation = { reservation_id: "stay-1", property_id: "place-1", check_in: "2099-06-01", check_out: "2099-06-04", guest_count: 2, status: "CONFIRMED" };
const paged = (data: unknown[], page = 1, total = data.length) => ({ body: { data, page: { page, page_size: 3, total } } });
function signIn(role = "guest") {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: `${role}-1`, role } }));
}
function mount(extra?: React.ReactNode) {
  return render(<AuthProvider><MemoryRouter><GuestDashboard />{extra}</MemoryRouter></AuthProvider>);
}
const region = (name: string) => within(screen.getByRole("region", { name }));
beforeEach(() => {
  sessionStorage.clear(); signIn();
  server({ "/bookings/byGuest": () => paged([]), "/properties/saved": () => paged([]), "/threads/byUser": () => paged([]) });
});

it("loads the guest's own sections with separate date filters and working links", async () => {
  server({
    "/bookings/byGuest": body => paged([{ ...reservation, reservation_id: body.upcoming ? "upcoming-1" : "history-1" }]),
    "/properties/get": () => ok({ title: "Garden apartment", city: "San Jose" }),
    "/properties/saved": () => paged([{ property_id: "saved-1", title: "Ocean cottage", city: "Santa Cruz", state: "CA", nightly_price: 120.5, status: "ACTIVE" }]),
    "/threads/byUser": () => paged([{ thread_id: "thread-1", participants: [{ user_id: "host-1", role: "host" }], property_id: null, unread_count: 2, last_message: { message_text: "Welcome to your stay", timestamp: "2026-11-27T12:00:00Z" } }]),
    "/hosts/get": () => ok({ name: "Dev Patel" }),
  });
  mount();
  expect(await screen.findByText("Ocean cottage")).toBeInTheDocument();
  expect(await screen.findByText("Dev Patel")).toBeInTheDocument();
  expect(region("Upcoming").getByRole("link", { name: /Garden apartment/ })).toHaveAttribute("href", "/trips/upcoming-1");
  expect(region("History").getByRole("link", { name: /Garden apartment/ })).toHaveAttribute("href", "/trips/history-1");
  expect(region("Saved").getByRole("link", { name: /Ocean cottage/ })).toHaveAttribute("href", "/book/saved-1");
  expect(region("Saved").getByText("$120.50")).toBeInTheDocument();
  expect(region("Messages").getByText("2 unread")).toBeInTheDocument();
  expect(region("Messages").getByRole("link", { name: /Dev Patel/ })).toHaveAttribute("href", "/messages/thread-1");
  expect(log.calls).toEqual(expect.arrayContaining([
    { path: "/bookings/byGuest", body: { guest_id: "guest-1", upcoming: true, page: 1, page_size: 3 } },
    { path: "/bookings/byGuest", body: { guest_id: "guest-1", upcoming: false, page: 1, page_size: 3 } },
  ]));
  expect(log.calls.some(call => call.path === "/messages/list")).toBe(false);
});

it("keeps successful sections visible and retries only the failed section", async () => {
  let broken = true;
  server({ "/bookings/byGuest": () => paged([]), "/threads/byUser": () => paged([]),
    "/properties/saved": () => broken ? fail(503, "UNAVAILABLE", "Saved listings are unavailable") : paged([]) });
  mount();
  expect(await screen.findByText("Saved listings are unavailable")).toBeInTheDocument();
  expect(region("Upcoming").getByText("No upcoming stays or requests")).toBeInTheDocument();
  broken = false;
  await userEvent.click(region("Saved").getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("No saved places yet")).toBeInTheDocument();
  expect(log.calls.filter(call => call.path === "/bookings/byGuest")).toHaveLength(2);
});

it("pages each section independently while analytics reports its own service error", async () => {
  server({ "/bookings/byGuest": body => paged([], body.page, 0), "/threads/byUser": () => paged([]),
    "/properties/saved": body => paged([{ property_id: `place-${body.page}`, title: `Saved page ${body.page}`, city: "San Jose", state: "CA", nightly_price: 100, status: "ACTIVE" }], body.page, 4) });
  mount();
  expect(await screen.findByText("Saved page 1")).toBeInTheDocument();
  await userEvent.click(region("Saved").getByRole("button", { name: "Next" }));
  expect(await screen.findByText("Saved page 2")).toBeInTheDocument();
  expect(screen.queryByText("Saved page 1")).not.toBeInTheDocument();
  expect(region("Saved").getByRole("button", { name: "Next" })).toBeDisabled();
  expect(region("Reviews").getByRole("link", { name: "Find a trip in History" })).toHaveAttribute("href", "#history");
  expect(region("Recommendation activity").getByText(/Individual recommendation history is not available yet/)).toBeInTheDocument();
  expect(await region("Analytics").findByText("Activity is unavailable")).toBeInTheDocument();
  expect(log.calls.every(call => !/reviews/.test(call.path))).toBe(true);
});

it("clears the previous guest's data and ignores their late responses after switching accounts", async () => {
  let finishOld!: (response: Response) => void;
  vi.stubGlobal("fetch", vi.fn(async (path: string, options: RequestInit) => {
    const body = options.body ? JSON.parse(String(options.body)) : {};
    if (path.startsWith("/analytics/")) return new Response(JSON.stringify({ error: { message: "Activity unavailable" } }), { status: 503 });
    if (path === "/auth/login") return new Response(JSON.stringify({ data: { token: "new", expires_in: 3600, user: { id: "guest-2", role: "guest" } } }));
    if (path === "/properties/saved") return new Response(JSON.stringify({ data: (options.headers as Record<string, string>).Authorization === "Bearer tok" ? [{ property_id: "private-place", title: "Previous guest’s saved place", city: "San Jose", state: "CA", nightly_price: 120, status: "ACTIVE" }] : [] }));
    if (path === "/bookings/byGuest" && body.guest_id === "guest-1" && body.upcoming) return new Promise<Response>(resolve => { finishOld = resolve; });
    return new Response(JSON.stringify({ data: [] }));
  }));
  function Switch() { const { login } = useAuth(); return <button onClick={() => login("next@example.test", "test", "guest")}>Switch guest</button>; }
  mount(<Switch />);
  await waitFor(() => expect(finishOld).toBeDefined());
  expect(await screen.findByText("Previous guest’s saved place")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Switch guest" }));
  await waitFor(() => expect(screen.queryByText("Previous guest’s saved place")).not.toBeInTheDocument());
  await act(async () => finishOld(new Response(JSON.stringify({ data: [reservation] }))));
  await waitFor(() => expect(region("Upcoming").getByText("No upcoming stays or requests")).toBeInTheDocument());
  expect(screen.queryByText(/stay-1/)).not.toBeInTheDocument();
});

it("does not fetch guest data for a host", async () => {
  signIn("host"); mount();
  expect(await screen.findByText("This page is for guests")).toBeInTheDocument();
  expect(log.calls).toHaveLength(0);
});

it("links an eligible unreviewed trip to its review panel using the server prompt", async () => {
  server({ "/bookings/byGuest": body => paged(body.upcoming ? [] : [{ ...reservation, check_out: "2025-06-04", review_prompt: true }]), "/properties/get": () => ok({ title: "Garden apartment" }), "/properties/saved": () => paged([]), "/threads/byUser": () => paged([]) });
  mount();
  expect(await screen.findByRole("link", { name: "Review your stay" })).toHaveAttribute("href", "/trips/stay-1#review");
  expect(region("Upcoming").queryByRole("link", { name: "Review your stay" })).not.toBeInTheDocument();
});
