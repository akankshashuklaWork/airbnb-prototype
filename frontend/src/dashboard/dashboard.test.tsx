import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "../auth/AuthContext";
import { fail, log, ok, server } from "../test/helpers";
import { GuestDashboard } from "./GuestDashboard";

const reservation = { guest_id: "guest-1", reservation_id: "stay-1", property_id: "place-1", check_in: "2099-06-01", check_out: "2099-06-04", guest_count: 2, status: "CONFIRMED" };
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
  expect(region("Saved").getByRole("link", { name: /Ocean cottage/ })).toHaveAttribute("href", "/property/saved-1");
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
  expect(log.calls.filter(call => call.path === "/bookings/byGuest")).toHaveLength(3);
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
  expect(region("Reviews").getByText("No past stays to review yet")).toBeInTheDocument();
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

const pastStay = { ...reservation, check_in: "2025-06-01", check_out: "2025-06-04" };
const review = { review_id: "review-1", reservation_id: "stay-1", property_id: "place-1", guest_id: "guest-1", host_id: "host-1", rating: 5, review_text: "A lovely quiet stay", created_datetime: "2025-06-05T12:00:00Z", response_text: "Thank you for visiting", response_datetime: "2025-06-06T12:00:00Z" };
const baseRoutes = { "/properties/get": () => ok({ title: "Garden apartment", city: "San Jose" }), "/properties/saved": () => paged([]), "/threads/byUser": () => paged([]) };

it("shows each past stay's persisted review and host reply, including cancelled stays", async () => {
  server({ ...baseRoutes,
    "/bookings/byGuest": body => paged(body.upcoming ? [] : [pastStay, { ...pastStay, reservation_id: "cancelled-stay", status: "CANCELLED" }]),
    "/reviews/byProperty": () => paged([{ ...review, reservation_id: "other-stay", review_text: "Another guest's private dashboard entry" }, review, { ...review, review_id: "cancelled-review", reservation_id: "cancelled-stay", review_text: "My review still exists after cancellation", response_text: null }]),
  });
  mount();
  expect(await region("Reviews").findByText("A lovely quiet stay")).toBeInTheDocument();
  expect(region("Reviews").getByText("Thank you for visiting")).toBeInTheDocument();
  expect(await region("Reviews").findByText("My review still exists after cancellation")).toBeInTheDocument();
  expect(region("Reviews").queryByText("Another guest's private dashboard entry")).not.toBeInTheDocument();
  expect(region("Reviews").getAllByRole("link", { name: /Open trip and review/ }).map(link => link.getAttribute("href"))).toEqual(["/trips/stay-1#review", "/trips/cancelled-stay#review"]);
});

it("pages past stays in Reviews independently and distinguishes missing reviews from eligibility", async () => {
  server({ ...baseRoutes,
    "/bookings/byGuest": body => body.upcoming ? paged([]) : paged([{ ...pastStay, reservation_id: `past-${body.page}`, status: body.page === 1 ? "CONFIRMED" : "CANCELLED" }], body.page, 4),
    "/reviews/byProperty": () => paged([]),
  });
  mount();
  expect(await region("Reviews").findByRole("link", { name: "Review this stay" })).toHaveAttribute("href", "/trips/past-1#review");
  expect(region("Reviews").getByText("Page 1 · 4 past stays")).toBeInTheDocument();
  await userEvent.click(region("Reviews").getByRole("button", { name: "Next" }));
  expect(await region("Reviews").findByText("No review was published for this stay.")).toBeInTheDocument();
  expect(region("Reviews").queryByRole("link", { name: "Review this stay" })).not.toBeInTheDocument();
  expect(region("Reviews").getByText("Page 2 · 4 past stays")).toBeInTheDocument();
  expect(region("History").getByText("Page 1 · 4 total")).toBeInTheDocument();
  expect(region("Reviews").getByRole("button", { name: "Next" })).toBeDisabled();
});

it("retries a failed review lookup without refetching bookings or hiding other sections", async () => {
  let broken = true;
  server({ ...baseRoutes,
    "/bookings/byGuest": body => paged(body.upcoming ? [] : [pastStay]),
    "/reviews/byProperty": () => broken ? fail(503, "UNAVAILABLE", "Review service unavailable") : paged([review]),
  });
  mount();
  expect(await region("Reviews").findByText("Review service unavailable")).toBeInTheDocument();
  expect(region("Saved").getByText("No saved places yet")).toBeInTheDocument();
  broken = false;
  await userEvent.click(region("Reviews").getByRole("button", { name: "Try again" }));
  expect(await region("Reviews").findByText("A lovely quiet stay")).toBeInTheDocument();
  expect(log.calls.filter(call => call.path === "/bookings/byGuest")).toHaveLength(3);
});

it("retries the past-stay list in Reviews independently when its bookings request fails", async () => {
  let broken = true;
  server({ ...baseRoutes,
    "/bookings/byGuest": body => body.upcoming ? paged([]) : broken ? fail(503, "UNAVAILABLE", "Past stays unavailable") : paged([pastStay]),
    "/reviews/byProperty": () => paged([review]),
  });
  mount();
  expect(region("Reviews").getByRole("status", { name: "Loading reviews" })).toBeInTheDocument();
  expect(await region("Reviews").findByText("Past stays unavailable")).toBeInTheDocument();
  expect(region("Upcoming").getByText("No upcoming stays or requests")).toBeInTheDocument();
  broken = false;
  await userEvent.click(region("Reviews").getByRole("button", { name: "Try again" }));
  expect(await region("Reviews").findByText("A lovely quiet stay")).toBeInTheDocument();
  expect(region("History").getByText("Past stays unavailable")).toBeInTheDocument();
  expect(log.calls.filter(call => call.path === "/bookings/byGuest")).toHaveLength(4);
});

it("aborts review lookups and discards the old guest's late review after account switch", async () => {
  let resolveReview!: (response: Response) => void;
  let reviewSignal: AbortSignal | undefined;
  vi.stubGlobal("fetch", vi.fn(async (path: string, options: RequestInit) => {
    const body = options.body ? JSON.parse(String(options.body)) : {};
    if (path.startsWith("/analytics/")) return new Response(JSON.stringify({ error: { message: "Activity unavailable" } }), { status: 503 });
    if (path === "/auth/login") return new Response(JSON.stringify({ data: { token: "new", expires_in: 3600, user: { id: "guest-2", role: "guest" } } }));
    if (path === "/bookings/byGuest") return new Response(JSON.stringify({ data: body.guest_id === "guest-1" && !body.upcoming ? [pastStay] : [] }));
    if (path === "/reviews/byProperty") {
      reviewSignal = options.signal as AbortSignal;
      return new Promise<Response>(resolve => { resolveReview = resolve; });
    }
    if (path === "/properties/get") return new Response(JSON.stringify(ok({ title: "Garden apartment" }).body));
    return new Response(JSON.stringify({ data: [] }));
  }));
  function Switch() { const { login } = useAuth(); return <button onClick={() => login("next@example.test", "test", "guest")}>Switch guest</button>; }
  mount(<Switch />);
  await waitFor(() => expect(resolveReview).toBeDefined());
  await userEvent.click(screen.getByRole("button", { name: "Switch guest" }));
  expect(await region("Reviews").findByText("No past stays to review yet")).toBeInTheDocument();
  expect(reviewSignal?.aborted).toBe(true);
  await act(async () => resolveReview(new Response(JSON.stringify({ data: [review] }))));
  expect(screen.queryByText("A lovely quiet stay")).not.toBeInTheDocument();
});

it("asks the messaging service only for what its API accepts (found by a real-stack run: a page_size field gave HTTP 422) and shows the newest three", async () => {
  const thread = (n: number) => ({ thread_id: `thread-${n}`, participants: [{ user_id: "host-1", role: "host" }], property_id: null, unread_count: 0, last_message: { message_text: `Message ${n}`, timestamp: "2026-11-27T12:00:00Z" } });
  server({
    "/bookings/byGuest": () => paged([]), "/properties/saved": () => paged([]),
    // the real service: user_id and page only, anything else is rejected, 20 a page
    "/threads/byUser": body => Object.keys(body).some(key => !["user_id", "page"].includes(key))
      ? fail(422, "VALIDATION_ERROR", "Extra inputs are not permitted")
      : { body: { data: [1, 2, 3, 4, 5].map(thread), page: { page: 1, page_size: 20, total: 5 } } },
    "/hosts/get": () => ok({ name: "Dev Patel" }),
  });
  mount();
  expect(await region("Messages").findAllByRole("link", { name: /Dev Patel/ })).toHaveLength(3);
  expect(region("Messages").getByText("Message 1")).toBeInTheDocument();
  expect(region("Messages").queryByText("Message 4")).not.toBeInTheDocument();
  expect(region("Messages").getByText("Showing the latest 3 of 5 conversations. Open the inbox for the rest.")).toBeInTheDocument();
  expect(region("Messages").queryByRole("button", { name: "Next" })).not.toBeInTheDocument();
  expect(log.calls.filter(call => call.path === "/threads/byUser").every(call => JSON.stringify(call.body) === JSON.stringify({ user_id: "guest-1", page: 1 }))).toBe(true);
});
