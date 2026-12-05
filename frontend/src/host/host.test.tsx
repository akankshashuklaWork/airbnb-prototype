import { act, fireEvent, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { fail, log, ok, server } from "../test/helpers";
import { ToastProvider } from "../ui";
import { propertyChanged, useHostQuery } from "./data";
import { HostConsole } from "./HostConsole";

const listing = { property_id: "prop-1", title: "Garden studio", city: "San Jose", state: "CA", nightly_price: 125, capacity: 2 };
const now = new Date();
const next = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1)).toISOString().slice(0, 7);
const day = (n: number) => `${next}-${String(n).padStart(2, "0")}`;
const long = (n: number) => new Date(`${day(n)}T00:00:00Z`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
const booking = { reservation_id: "res-1", guest_id: "guest-1", status: "PENDING", check_in: day(10), check_out: day(12), guest_count: 2, row_version: 3, price_breakdown: { total: 280 }, guest_message: "Looking forward to our stay." };
const available = { availability_version: 7, blocked: [], reserved: [] };
const paged = (data: unknown[], total: number) => ({ body: { data, page: { page: 1, page_size: 6, total } } });
const routes = () => ({
  "/properties/search": () => ok([listing]),
  "/bookings/byProperty": () => ok([booking]),
  "/properties/availability": () => ok(available),
});
const mount = (entry = "/host") => render(<AuthProvider><ToastProvider><MemoryRouter initialEntries={[entry]}><HostConsole /></MemoryRouter></ToastProvider></AuthProvider>);
const manage = async () => { await userEvent.click(await screen.findByRole("button", { name: "Manage listing: Garden studio" })); await screen.findByText("Reservation res-1"); };
const calendar = async () => { await manage(); await userEvent.click(screen.getByRole("button", { name: "Calendar" })); await userEvent.click(screen.getByRole("button", { name: "Next month" })); await screen.findByRole("table", { name: "Nightly availability" }); };
const fill = (first: number, last: number) => { fireEvent.change(screen.getByLabelText(/^First night/), { target: { value: day(first) } }); fireEvent.change(screen.getByLabelText(/^Last night/), { target: { value: day(last) } }); };

beforeEach(() => {
  sessionStorage.clear(); // a test that ends mid-recovery must not leak its saved action into the next one
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: "host-1", role: "host" } }));
});

it("loads only the signed-in host's listings and pages beyond the first six", async () => {
  server({ ...routes(), "/properties/search": body => paged([{ ...listing, title: body.page === 1 ? "Garden studio" : "Lake house" }], 7) });
  mount();
  expect(await screen.findByText("Garden studio")).toBeInTheDocument();
  expect(log.calls.find(call => call.path === "/properties/search")).toEqual({ path: "/properties/search", body: { host_id: "host-1", page: 1, page_size: 6 } });
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  expect(await screen.findByText("Lake house")).toBeInTheDocument();
  expect(log.calls.at(-1)?.body).toEqual({ host_id: "host-1", page: 2, page_size: 6 });
});

it("does not send a public search while signed out", () => {
  sessionStorage.clear(); server(routes()); mount(); expect(log.calls).toHaveLength(0);
});

it("keeps focus in context when opening and leaving a listing", async () => {
  server(routes()); mount();
  const button = await screen.findByRole("button", { name: "Manage listing: Garden studio" });
  button.focus();
  await userEvent.keyboard("{Enter}");
  expect(screen.getByRole("heading", { name: "Garden studio", level: 1 })).toHaveFocus();
  screen.getByRole("button", { name: "All listings" }).focus();
  await userEvent.keyboard("{Enter}");
  expect(screen.getByRole("heading", { name: "Your listings", level: 1 })).toHaveFocus();
});

it("shows an empty state and recovers from listing errors with a trace ID", async () => {
  let failed = true;
  server({ ...routes(), "/properties/search": () => failed ? fail(503, "UNAVAILABLE", "Listings unavailable") : ok([]) });
  mount(); expect(await screen.findByText("Listings unavailable")).toBeInTheDocument();
  expect(screen.getByText("trace-err")).toBeInTheDocument(); failed = false;
  await userEvent.click(within(screen.getByText("Listings unavailable").closest('[role="alert"]') as HTMLElement).getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("No listings to show")).toBeInTheDocument();
});

it("filters and pages reservations for the selected property, resetting the page for a new filter", async () => {
  server({ ...routes(), "/bookings/byProperty": body => paged([{ ...booking, reservation_id: `res-${body.page}` }], 11) });
  mount(); await manage();
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  await screen.findByText("Reservation res-2");
  await userEvent.selectOptions(screen.getByLabelText("Status"), "CONFIRMED");
  await screen.findByText("Reservation res-1");
  expect(log.calls.at(-1)?.body).toEqual({ property_id: "prop-1", page: 1, page_size: 10, status: ["CONFIRMED"] });
});

it("approves with the displayed row version and reloads the authoritative status", async () => {
  let approved = false;
  server({ ...routes(), "/bookings/byProperty": () => ok([{ ...booking, status: approved ? "CONFIRMED" : "PENDING" }]), "/bookings/approve": () => { approved = true; return ok({}); } });
  mount(); await manage();
  await userEvent.click(screen.getByRole("button", { name: "Approve request" }));
  await userEvent.click(screen.getByRole("button", { name: "Confirm approval" }));
  expect(await screen.findByText("Approved", { selector: "span" })).toBeInTheDocument();
  expect(log.calls.find(c => c.path === "/bookings/approve")?.body).toEqual({ reservation_id: "res-1", expected_row_version: 3 });
  expect(screen.queryByText("CONFIRMED")).not.toBeInTheDocument();
});

it("retries an uncertain cancellation with the same reason and idempotency key", async () => {
  let tries = 0;
  server({ ...routes(), "/bookings/byProperty": () => ok([{ ...booking, status: "CONFIRMED" }]), "/bookings/cancel": () => ++tries === 1 ? fail(503, "UNAVAILABLE", "Temporary outage") : ok({}) });
  mount(); await manage();
  await userEvent.click(screen.getByRole("button", { name: "Cancel reservation" }));
  expect(screen.getByRole("button", { name: "Confirm cancellation" })).toBeDisabled();
  await userEvent.type(screen.getByLabelText(/cancellation reason/i), "Emergency repairs");
  await userEvent.click(screen.getByRole("button", { name: "Confirm cancellation" }));
  expect(await screen.findByText("Temporary outage")).toBeInTheDocument();
  expect(screen.getByLabelText(/cancellation reason/i)).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: /Check (approval|cancellation|decline) result/ }));
  expect(await screen.findByText("Reservation cancelled")).toBeInTheDocument();
  const calls = vi.mocked(fetch).mock.calls.filter(([path]) => path === "/bookings/cancel");
  expect(calls).toHaveLength(2);
  expect(calls[0][1]?.body).toBe(calls[1][1]?.body);
  const key = (calls[0][1]?.headers as Record<string, string>)["Idempotency-Key"];
  expect(key).toBeTruthy();
  expect((calls[1][1]?.headers as Record<string, string>)["Idempotency-Key"]).toBe(key);
});

it("shows a rejected request, whose price_breakdown is empty, without a NaN total", async () => {
  server({ ...routes(), "/bookings/byProperty": () => ok([
    { ...booking, status: "REJECTED", price_breakdown: {} },
    { ...booking, reservation_id: "res-2", status: "PENDING" },
  ]) });
  mount(); await manage();
  await screen.findByText("Reservation res-2");
  expect(screen.getByText(/280/)).toBeInTheDocument(); // the normal row still shows its total
  expect(document.body.textContent).not.toMatch(/NaN/);
  expect(screen.getAllByText(/2 guests/)).toHaveLength(2);
});

it("tells the host nothing changed when an approval is refused because property-service is down", async () => {
  let tries = 0;
  let approved = false;
  server({ ...routes(), "/bookings/byProperty": () => ok([{ ...booking, status: approved ? "CONFIRMED" : "PENDING" }]),
    "/bookings/approve": () => ++tries === 1 ? fail(503, "DEPENDENCY_UNAVAILABLE", "Property service is unavailable") : (approved = true, ok({})) });
  mount(); await manage();
  await userEvent.click(screen.getByRole("button", { name: "Approve request" }));
  await userEvent.click(screen.getByRole("button", { name: "Confirm approval" }));
  expect(await screen.findByText("Approval not completed")).toBeInTheDocument();
  expect(screen.getByText(/nothing was changed\. Try again in a moment/)).toBeInTheDocument();
  expect(screen.queryByText(/may already be complete/)).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Try approval again" }));
  expect(await screen.findByText("Reservation approved")).toBeInTheDocument();
  const calls = vi.mocked(fetch).mock.calls.filter(([path]) => path === "/bookings/approve");
  expect(calls).toHaveLength(2);
  expect(calls[1][1]?.body).toBe(calls[0][1]?.body); // same request, same key
  expect((calls[1][1]?.headers as Record<string, string>)["Idempotency-Key"]).toBe((calls[0][1]?.headers as Record<string, string>)["Idempotency-Key"]);
});

it("keeps the cautious wording for an approval whose outcome is truly unknown", async () => {
  server({ ...routes(), "/bookings/approve": () => fail(503, "UNAVAILABLE", "Temporary outage") });
  mount(); await manage();
  await userEvent.click(screen.getByRole("button", { name: "Approve request" }));
  await userEvent.click(screen.getByRole("button", { name: "Confirm approval" }));
  expect(await screen.findByText("Approval confirmation pending")).toBeInTheDocument();
  expect(screen.getByText(/may already be complete/)).toBeInTheDocument();
});

it("declines a request without requiring an optional reason", async () => {
  server({ ...routes(), "/bookings/decline": () => ok({}) }); mount(); await manage();
  await userEvent.click(screen.getByRole("button", { name: "Decline request" }));
  await userEvent.click(screen.getByRole("button", { name: "Confirm decline" }));
  expect(await screen.findByText("Request declined")).toBeInTheDocument();
  expect(log.calls.find(c => c.path === "/bookings/decline")?.body).toEqual({ reservation_id: "res-1" });
});

it("refreshes a conflicting approval and explains that dates are unavailable", async () => {
  let conflict = false;
  server({ ...routes(), "/bookings/byProperty": () => ok([{ ...booking, status: conflict ? "DECLINED" : "PENDING" }]), "/bookings/approve": () => { conflict = true; return fail(409, "DATES_UNAVAILABLE", "The request has been declined"); } });
  mount(); await manage(); await userEvent.click(screen.getByRole("button", { name: "Approve request" })); await userEvent.click(screen.getByRole("button", { name: "Confirm approval" }));
  expect(await screen.findByText("Dates no longer available")).toBeInTheDocument();
  expect(await screen.findByText("Declined", { selector: "span" })).toBeInTheDocument();
});

it("blocks inclusive selected nights using an exclusive API end and current version", async () => {
  server(routes()); mount(); await calendar(); fill(2, 4);
  await userEvent.click(screen.getByRole("button", { name: "Block nights" }));
  expect(await screen.findByText("Nights blocked")).toBeInTheDocument();
  expect(log.calls.find(c => c.body.action === "BLOCK")?.body).toEqual({ action: "BLOCK", property_id: "prop-1", start_date: day(2), end_date: day(5), expected_version: 7 });
  expect(log.calls.at(-1)?.body.action).toBe("QUERY");
});

it("selects a range by dragging without saving until the host confirms", async () => {
  server(routes()); mount(); await calendar();
  const first = screen.getByRole("button", { name: `${long(2)}, Available` });
  const last = screen.getByRole("button", { name: `${long(4)}, Available` });
  // jsdom lacks PointerEvent, but these events exercise the same pointer properties as the browser.
  vi.stubGlobal("PointerEvent", MouseEvent);
  fireEvent(first, Object.assign(new MouseEvent("pointerdown", { bubbles: true, button: 0 }), { pointerType: "mouse" }));
  fireEvent(last, new MouseEvent("pointerover", { bubbles: true, buttons: 1 }));
  fireEvent.pointerUp(last);
  expect(screen.getByLabelText(/^First night/)).toHaveValue(day(2));
  expect(screen.getByLabelText(/^Last night/)).toHaveValue(day(4));
  expect(log.calls.some(c => c.body.action === "BLOCK")).toBe(false);
});

it("prevents ranges crossing reserved nights and unblocks only the chosen host interval", async () => {
  server({ ...routes(), "/properties/availability": () => ok({ ...available, reserved: [{ start_date: day(3), end_date: day(5) }], blocked: [{ availability_id: "block-1", start_date: day(8), end_date: day(10) }] }) });
  mount(); await calendar(); fill(2, 5);
  expect(screen.getByRole("button", { name: "Block nights" })).toBeDisabled();
  expect(screen.getByRole("button", { name: new RegExp(`${long(3)}, Reserved`) })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: /^Unblock / }));
  expect(await screen.findByText("Nights unblocked")).toBeInTheDocument();
  expect(log.calls.find(c => c.body.action === "UNBLOCK")?.body).toEqual({ action: "UNBLOCK", property_id: "prop-1", availability_id: "block-1" });
});

it("reloads a stale calendar after 409 and disables a now-conflicting selection", async () => {
  let taken = false;
  server({ ...routes(), "/properties/availability": body => {
    if (body.action === "BLOCK") { taken = true; return fail(409, "DATES_UNAVAILABLE", "Dates taken"); }
    return ok({ ...available, reserved: taken ? [{ start_date: day(2), end_date: day(4) }] : [] });
  } });
  mount(); await calendar(); fill(2, 3); await userEvent.click(screen.getByRole("button", { name: "Block nights" }));
  expect(await screen.findByText("Dates no longer available")).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: new RegExp(`${long(2)}, Reserved`) })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Block nights" })).toBeDisabled();
});

it("ignores a late response from the previously selected property", async () => {
  server({ ...routes(), "/properties/search": () => ok([listing, { ...listing, property_id: "prop-2", title: "Lake house" }]) });
  const original = fetch;
  let release!: (value: Response) => void;
  vi.stubGlobal("fetch", vi.fn((path: RequestInfo | URL, init?: RequestInit) => {
    if (String(path) === "/bookings/byProperty" && JSON.parse(String(init?.body)).property_id === "prop-1") return new Promise<Response>(resolve => { release = resolve; });
    return original(path, init);
  }));
  mount(); await userEvent.click(await screen.findByRole("button", { name: "Manage listing: Garden studio" }));
  await waitFor(() => expect(release).toBeDefined());
  await userEvent.click(screen.getByRole("button", { name: "All listings" }));
  await userEvent.click(screen.getByRole("button", { name: "Manage listing: Lake house" }));
  await screen.findByText("Reservation res-1");
  await act(async () => release(new Response(JSON.stringify({ data: [{ ...booking, reservation_id: "stale-reservation" }] }))));
  expect(screen.queryByText("Reservation stale-reservation")).not.toBeInTheDocument();
});

it("has labeled, accessible reservation and calendar controls", async () => {
  server(routes()); const { container } = mount(); await manage();
  expect((await axe(container, { rules: { "color-contrast": { enabled: false } } })).violations).toEqual([]);
  await userEvent.click(screen.getByRole("button", { name: "Calendar" }));
  await screen.findByRole("table", { name: "Nightly availability" });
  expect((await axe(container, { rules: { "color-contrast": { enabled: false } } })).violations).toEqual([]);
});

it("keeps calendar actions unavailable when revisiting a month while it refreshes", async () => {
  server(routes()); mount(); await calendar();
  const original = fetch;
  vi.stubGlobal("fetch", vi.fn((path: RequestInfo | URL, init?: RequestInit) => String(path) === "/properties/availability" ? new Promise<Response>(() => {}) : original(path, init)));
  await userEvent.click(screen.getByRole("button", { name: "Next month" }));
  await userEvent.click(screen.getByRole("button", { name: "Previous month" }));
  expect(screen.getByText("Loading availability…")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Block nights" })).toBeDisabled();
});

it("restores a cancelled reservation's unfinished release after leaving the page", async () => {
  let tries = 0;
  server({ ...routes(), "/bookings/byProperty": () => ok([{ ...booking, status: tries ? "CANCELLED" : "CONFIRMED" }]), "/bookings/cancel": () => ++tries === 1 ? fail(503, "DEPENDENCY_UNAVAILABLE", "Cancelled, but freeing nights failed") : ok({}) });
  const app = mount(); await manage();
  await userEvent.click(screen.getByRole("button", { name: "Cancel reservation" }));
  await userEvent.type(screen.getByLabelText(/cancellation reason/i), "Emergency repairs");
  await userEvent.click(screen.getByRole("button", { name: "Confirm cancellation" }));
  await screen.findByText("Cancelled, but freeing nights failed");
  app.unmount(); mount(); await manage();
  await userEvent.click(await screen.findByRole("button", { name: /Check (approval|cancellation|decline) result/ }));
  expect(await screen.findByText("Reservation cancelled")).toBeInTheDocument();
  const calls = vi.mocked(fetch).mock.calls.filter(([path]) => path === "/bookings/cancel");
  expect(calls).toHaveLength(2);
  expect(calls[1][1]?.body).toBe(calls[0][1]?.body);
  expect((calls[1][1]?.headers as Record<string, string>)["Idempotency-Key"]).toBe((calls[0][1]?.headers as Record<string, string>)["Idempotency-Key"]);
});

it("refreshes the visible reservations after returning while an approval is still in flight", async () => {
  let approved = false;
  server({ ...routes(), "/bookings/byProperty": () => ok([{ ...booking, status: approved ? "CONFIRMED" : "PENDING" }]) });
  const original = fetch;
  let finish!: (value: Response) => void;
  vi.stubGlobal("fetch", vi.fn((path: RequestInfo | URL, init?: RequestInit) => String(path) === "/bookings/approve" ? new Promise<Response>(resolve => { finish = resolve; }) : original(path, init)));
  mount(); await manage(); await userEvent.click(screen.getByRole("button", { name: "Approve request" })); await userEvent.click(screen.getByRole("button", { name: "Confirm approval" }));
  await userEvent.click(screen.getByRole("button", { name: "Calendar" }));
  await userEvent.click(screen.getByRole("button", { name: "Reservations" }));
  await screen.findByText("Reservation res-1");
  approved = true;
  await act(async () => finish(new Response(JSON.stringify({ data: {} }))));
  expect(await screen.findByText("Approved", { selector: "span" })).toBeInTheDocument();
});

it("retains the exact approval key after a network timeout", async () => {
  server({ ...routes(), "/bookings/approve": () => ok({}) });
  const original = fetch;
  let first = true;
  vi.stubGlobal("fetch", vi.fn((path: RequestInfo | URL, init?: RequestInit) => {
    if (String(path) === "/bookings/approve" && first) {
      first = false;
      return new Promise<Response>((_, reject) => init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true }));
    }
    return original(path, init);
  }));
  mount(); await manage(); await userEvent.click(screen.getByRole("button", { name: "Approve request" }));
  vi.useFakeTimers();
  try {
    fireEvent.click(screen.getByRole("button", { name: "Confirm approval" }));
    await act(async () => { await vi.advanceTimersByTimeAsync(20001); });
    expect(screen.getByText("The server has not confirmed the change. Retry to check the result.")).toBeInTheDocument();
  } finally { vi.useRealTimers(); }
  await userEvent.click(screen.getByRole("button", { name: /Check (approval|cancellation|decline) result/ }));
  await screen.findByText("Reservation approved");
  const calls = vi.mocked(fetch).mock.calls.filter(([path]) => path === "/bookings/approve");
  expect(calls[1][1]?.body).toBe(calls[0][1]?.body);
  expect((calls[1][1]?.headers as Record<string, string>)["Idempotency-Key"]).toBe((calls[0][1]?.headers as Record<string, string>)["Idempotency-Key"]);
});

it("does not send a booking action when its recovery record cannot be saved", async () => {
  server(routes()); mount(); await manage(); await userEvent.click(screen.getByRole("button", { name: "Approve request" }));
  const storage = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("Storage full"); });
  try {
    await userEvent.click(screen.getByRole("button", { name: "Confirm approval" }));
    expect(await screen.findByText(/Your browser could not save this action/)).toBeInTheDocument();
    expect(log.calls.some(c => c.path === "/bookings/approve")).toBe(false);
  } finally { storage.mockRestore(); }
});

it("refreshes the current calendar when a block finishes after tab navigation", async () => {
  let blocked = false;
  server({ ...routes(), "/properties/availability": () => ok({ ...available, blocked: blocked ? [{ availability_id: "block-1", start_date: day(2), end_date: day(4) }] : [] }) });
  const original = fetch;
  let finish!: (value: Response) => void;
  vi.stubGlobal("fetch", vi.fn((path: RequestInfo | URL, init?: RequestInit) => JSON.parse(String(init?.body)).action === "BLOCK" ? new Promise<Response>(resolve => { finish = resolve; }) : original(path, init)));
  mount(); await calendar(); fill(2, 3); await userEvent.click(screen.getByRole("button", { name: "Block nights" }));
  await userEvent.click(screen.getByRole("button", { name: "Reservations" }));
  await userEvent.click(screen.getByRole("button", { name: "Calendar" }));
  await userEvent.click(screen.getByRole("button", { name: "Next month" }));
  await screen.findByRole("table", { name: "Nightly availability" });
  blocked = true;
  await act(async () => finish(new Response(JSON.stringify({ data: {} }))));
  expect(await screen.findByRole("button", { name: `${long(2)}, Blocked` })).toBeDisabled();
});


// ---------------------------------------------------------------------------------------------------- US-23: live updates
class Sock {
  static all: Sock[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  sent: object[] = [];
  constructor(readonly url: string) { Sock.all.push(this); }
  send(data: string) { this.sent.push(JSON.parse(data)); }
  close() {}
  open() { act(() => this.onopen?.()); }
  push(frame: object) { act(() => this.onmessage?.({ data: JSON.stringify(frame) })); }
}
const live = () => { Sock.all = []; vi.stubGlobal("WebSocket", Sock); };
const calls = (path: string) => log.calls.filter(call => call.path === path).length;
afterEach(() => vi.unstubAllGlobals());

it("shows a new request the moment its push arrives, without blanking the list", async () => {
  live();
  let rows: object[] = [booking];
  server({ ...routes(), "/bookings/byProperty": () => ok(rows) });
  mount(); await manage();
  const socket = Sock.all.at(-1)!; socket.open();
  expect(socket.sent).toContainEqual({ action: "subscribe", channel: "user:host-1" });
  expect(socket.sent).toContainEqual({ action: "subscribe", channel: "property:prop-1" });
  rows = [booking, { ...booking, reservation_id: "res-2", guest_id: "guest-2" }];
  const before = calls("/bookings/byProperty");
  socket.push({ type: "booking.status", channel: "user:host-1", data: { reservation_id: "res-2", property_id: "prop-1", status: "PENDING" } });
  expect(screen.getByText("Reservation res-1")).toBeInTheDocument(); // still on screen while it reloads
  expect(screen.queryByText("Loading reservations…")).not.toBeInTheDocument();
  expect(await screen.findByText("Reservation res-2")).toBeInTheDocument();
  expect(calls("/bookings/byProperty")).toBe(before + 1);
});

it("lists pending requests across listings by name and opens the listing to decide", async () => {
  server({
    ...routes(),
    "/bookings/byHost": () => paged([{ ...booking, property_id: "prop-1" }], 1),
    "/properties/get": () => ok({ ...listing, host_id: "host-1", description: "A quiet studio.", property_type: "APARTMENT", country: "US", bedrooms: 1, bathrooms: 1, cleaning_fee: 20, rating: 0, review_count: 0, amenities: [], images: [], status: "ACTIVE", instant_book: false }),
  });
  mount();
  const section = await screen.findByRole("region", { name: "Requests waiting for you" });
  expect(await within(section).findByRole("heading", { name: "Garden studio", level: 3 })).toBeInTheDocument();
  expect(within(section).getByText("1 request needs a decision")).toBeInTheDocument();
  expect((await axe(section, { rules: { "color-contrast": { enabled: false } } })).violations).toEqual([]);
  expect(log.calls.find(call => call.path === "/bookings/byHost")?.body).toEqual({ host_id: "host-1", status: ["PENDING"], page: 1, page_size: 5 });
  await userEvent.click(within(section).getByRole("button", { name: /^Review request/ }));
  expect(await screen.findByRole("heading", { name: "Garden studio", level: 1 })).toBeInTheDocument();
  expect(await screen.findByText("Reservation res-1")).toBeInTheDocument();
});

it("says when no requests are waiting", async () => {
  server({ ...routes(), "/bookings/byHost": () => paged([], 0) });
  mount();
  expect(await screen.findByText(/No requests are waiting/)).toBeInTheDocument();
});

it("does not reload for a booking push about another listing, or for a push that is not a booking or availability change", async () => {
  live();
  server(routes());
  mount(); await manage();
  const socket = Sock.all.at(-1)!; socket.open();
  const before = calls("/bookings/byProperty");
  socket.push({ type: "booking.status", channel: "user:host-1", data: { reservation_id: "res-9", property_id: "prop-2", status: "PENDING" } });
  socket.push({ type: "message.new", channel: "user:host-1", data: { thread_id: "t" } });
  socket.push({ type: "pong" });
  await act(async () => {});
  expect(calls("/bookings/byProperty")).toBe(before);
});

it("reloads the calendar when the nights of the open listing change", async () => {
  live();
  server(routes());
  mount(); await calendar();
  const socket = Sock.all.at(-1)!; socket.open();
  const before = calls("/properties/availability");
  socket.push({ type: "availability.changed", channel: "property:prop-1", data: { start_date: day(10), end_date: day(12), action: "RESERVE", availability_version: 8 } });
  await waitFor(() => expect(calls("/properties/availability")).toBeGreaterThan(before));
  expect(screen.queryByText("Loading availability…")).not.toBeInTheDocument();
});

it("catches up over REST after the socket reconnects, so a missed push costs nothing", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    live();
    server(routes());
    mount(); await manage();
    const first = Sock.all.at(-1)!; first.open();
    const before = calls("/bookings/byProperty");
    act(() => first.onclose?.()); // the connection drops...
    await act(async () => { await vi.advanceTimersByTimeAsync(1100); }); // ...and the hook reconnects after its first delay
    Sock.all.at(-1)!.open();
    await waitFor(() => expect(calls("/bookings/byProperty")).toBeGreaterThan(before));
  } finally { vi.useRealTimers(); }
});

it("a refresh of the same query never renders an empty frame, but a different query never shows the old one's data", async () => {
  server({ "/bookings/byProperty": () => ok([booking]) });
  const seen: boolean[] = []; // for every render: was there data on screen?
  const { result, rerender } = renderHook(({ page }) => {
    const query = useHostQuery<unknown[]>("/bookings/byProperty", { property_id: "prop-1", page }, "prop-1");
    seen.push(!!query.result);
    return query;
  }, { initialProps: { page: 1 } });
  await waitFor(() => expect(result.current.result).toBeTruthy());

  seen.length = 0;
  const before = calls("/bookings/byProperty");
  act(() => propertyChanged("prop-1")); // the same query, refreshed (a live push)
  await waitFor(() => expect(calls("/bookings/byProperty")).toBe(before + 1));
  await act(async () => {});
  expect(seen.length).toBeGreaterThan(1);
  expect(seen.every(Boolean)).toBe(true); // no render in between had nothing to show

  seen.length = 0;
  rerender({ page: 2 }); // another page: the old page's rows must not be shown for it
  expect(seen[0]).toBe(false);
});

it("links each reservation's trace ID to the trace explorer", async () => {
  server({ ...routes(), "/bookings/byProperty": () => ok([{ ...booking, trace_id: "trace-res-1" }]) });
  mount(); await manage();
  expect(screen.getByRole("link", { name: "trace-res-1" })).toHaveAttribute("href", "/ops/trace/trace-res-1");
});
