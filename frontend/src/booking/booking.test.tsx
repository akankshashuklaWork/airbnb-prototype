import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { ProtectedRoute, RoleGuard } from "../auth/guards";
import { fail, ok, server } from "../test/helpers";
import { BookingPage } from "./BookingPage";
import { BookingStatusPage } from "./BookingStatusPage";
import { estimatePrice, today, validateTrip } from "./booking";

const listing = { property_id: "property-1", title: "Garden apartment", city: "San Jose", state: "CA", capacity: 4, nightly_price: 100, cleaning_fee: 25, status: "ACTIVE", images: [] };
const trip = { property_id: "property-1", check_in: "2099-06-01", check_out: "2099-06-04", guest_count: 2 };
const reservation = { ...trip, reservation_id: "reservation-1", status: "PENDING", guest_message: null, price_breakdown: { ...estimatePrice(3, 110, 25) }, history: [] };
const entry = "/book/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2";

function open(path = entry) {
  return render(<AuthProvider><MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/login" element={<p>Sign in to continue</p>} />
    <Route element={<ProtectedRoute />}><Route element={<RoleGuard role="guest" />}>
      <Route path="/book/:propertyId" element={<BookingPage />} />
      <Route path="/trips/:reservationId" element={<BookingStatusPage />} />
    </Route></Route>
  </Routes></MemoryRouter></AuthProvider>);
}
function signedIn(role = "guest") {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 600000, user: { id: "guest-1", role } }));
}
async function confirm() {
  await screen.findByRole("heading", { name: "Review your trip" });
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  await userEvent.type(screen.getByLabelText("Message to your host (optional)"), "Arriving around six.");
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
}
beforeEach(() => { sessionStorage.clear(); signedIn(); });
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

describe("booking rules", () => {
  it("takes today from the local calendar, not UTC", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2030, 0, 15, 23, 30)); // 23:30 local on 15 January, whatever the machine's offset
    expect(today()).toBe("2030-01-15");
    expect(validateTrip({ ...trip, check_in: "2030-01-15", check_out: "2030-01-17" }, 4)).toBeNull();
  });

  it("calculates cleaning and half-up service fees in cents", () => {
    expect(estimatePrice(3, 100, 25)).toMatchObject({ subtotal: 300, service_fee: 30, cleaning_fee: 25, total: 355 });
    expect(estimatePrice(1, 10.05, 0).service_fee).toBe(1.01);
  });
  it.each([
    [{ check_in: "" }, /Choose/],
    [{ check_in: "2020-01-01" }, /past/],
    [{ check_out: trip.check_in }, /after/],
    [{ check_out: "2099-07-02" }, /30 nights/],
    [{ check_in: "2099-02-30" }, /valid/],
    [{ guest_count: 5 }, /4 guests/],
    [{ guest_count: 1.5 }, /whole/],
  ])("rejects invalid trip %j", (changes, message) => {
    expect(validateTrip({ ...trip, ...changes }, 4)).toMatch(message);
  });
});

describe("guest booking flow", () => {
  it("shows three steps, all fees, and sends only the booking contract with a key", async () => {
    server({ "/properties/get": () => ok(listing), "/bookings/request": () => ok({ reservation_id: "reservation-1", status: "PROCESSING" }), "/bookings/get": () => ok(reservation) });
    const view = open();
    await confirm();
    expect(screen.getByRole("heading", { name: "Confirm and request" })).toHaveFocus();
    expect(screen.getByText("Service fee (10%)")).toBeInTheDocument();
    expect(screen.getByText("$355.00")).toBeInTheDocument();
    expect((await axe(view.container)).violations).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Request to book" }));
    expect(await screen.findByText("Waiting for your host")).toBeInTheDocument();
    expect(screen.getByText("$388.00")).toBeInTheDocument(); // authoritative server price
    const request = vi.mocked(fetch).mock.calls.find(([path]) => path === "/bookings/request")!;
    expect(JSON.parse(String(request[1]!.body))).toEqual({ ...trip, guest_message: "Arriving around six." });
    expect(new Headers(request[1]!.headers).get("Idempotency-Key")).toBeTruthy();
    expect(new Headers(request[1]!.headers).get("Authorization")).toBe("Bearer tok");
  });

  it("keeps the exact payload and key after a lost response and a page refresh", async () => {
    let count = 0;
    server({ "/properties/get": () => ok(listing), "/bookings/request": () => ++count === 1 ? fail(503, "UNAVAILABLE", "Please retry") : ok({ reservation_id: "reservation-1" }), "/bookings/get": () => ok(reservation) });
    const view = open();
    await confirm();
    await userEvent.click(screen.getByRole("button", { name: "Request to book" }));
    await screen.findByText("Please retry");
    expect(screen.queryByRole("button", { name: "Back" })).not.toBeInTheDocument();
    view.unmount();
    open();
    await userEvent.click(await screen.findByRole("button", { name: "Retry request" }));
    await screen.findByText("Waiting for your host");
    const requests = vi.mocked(fetch).mock.calls.filter(([path]) => path === "/bookings/request");
    expect(requests).toHaveLength(2);
    expect(requests[0][1]!.body).toBe(requests[1][1]!.body);
    expect(new Headers(requests[0][1]!.headers).get("Idempotency-Key")).toBe(new Headers(requests[1][1]!.headers).get("Idempotency-Key"));
  });

  it("does not submit twice while awaiting the response", async () => {
    server({ "/properties/get": () => ok(listing) });
    const initial = fetch;
    let finish!: (r: Response) => void;
    vi.stubGlobal("fetch", vi.fn((path, init) => path === "/bookings/request" ? new Promise<Response>(resolve => { finish = resolve; }) : initial(path, init)));
    open();
    await confirm();
    await userEvent.dblClick(screen.getByRole("button", { name: "Request to book" }));
    expect(screen.getByRole("button", { name: "Sending request…" })).toBeDisabled();
    expect(vi.mocked(fetch).mock.calls.filter(([p]) => p === "/bookings/request")).toHaveLength(1);
    await act(async () => finish(new Response(JSON.stringify({ error: { message: "Try later" } }), { status: 503 })));
  });

  it("keeps invalid guests on the review step and disables inactive listings", async () => {
    server({ "/properties/get": () => ok(listing) });
    const view = open();
    const guests = await screen.findByLabelText(/Guests/);
    await userEvent.clear(guests);
    await userEvent.type(guests, "5");
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("4 guests");
    expect(screen.getByRole("heading", { name: "Review your trip" })).toBeInTheDocument();
    view.unmount();
    server({ "/properties/get": () => ok({ ...listing, status: "INACTIVE" }) });
    open();
    expect(await screen.findByText("This stay is unavailable")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Continue" })).not.toBeInTheDocument();
  });

  it("requires sign-in and prevents hosts from requesting a stay", async () => {
    sessionStorage.clear();
    const view = open();
    expect(await screen.findByText("Sign in to continue")).toBeInTheDocument();
    view.unmount(); signedIn("host"); open();
    expect(await screen.findByText("This page is for guests")).toBeInTheDocument();
  });

  it("restores keyboard focus when returning to review the trip", async () => {
    server({ "/properties/get": () => ok(listing) });
    open();
    await screen.findByRole("heading", { name: "Review your trip" });
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    await userEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(screen.getByRole("heading", { name: "Review your trip" })).toHaveFocus();
  });

  it("clears an uncertain attempt when the retry is refused as invalid, so the guest can fix the dates", async () => {
    let calls = 0;
    server({ "/properties/get": () => ok(listing), "/bookings/request": () => ++calls === 1 ? fail(503, "UNAVAILABLE", "Response lost") : fail(422, "VALIDATION_ERROR", "Check-in is now in the past") });
    open(); await confirm();
    await userEvent.click(screen.getByRole("button", { name: "Request to book" }));
    await screen.findByText("Response lost");
    await userEvent.click(screen.getByRole("button", { name: "Retry request" }));
    // The API replays an accepted request before validating, so this 422 proves the key was never accepted.
    expect(await screen.findByRole("heading", { name: "Review your trip" })).toHaveFocus();
    expect(screen.getByRole("alert")).toHaveTextContent("Check-in is now in the past");
    expect(screen.getByLabelText(/Check-in/)).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Retry request" })).not.toBeInTheDocument();
    expect(sessionStorage.getItem("airbnb-prototype.booking:guest-1:property-1")).toBeNull();
    // Retries with the SAME key before that point are unchanged: the first send and the retry shared one key.
    const keys = vi.mocked(fetch).mock.calls.filter(([path]) => path === "/bookings/request").map(([, init]) => new Headers(init!.headers).get("Idempotency-Key"));
    expect(keys).toHaveLength(2);
    expect(new Set(keys).size).toBe(1);
  });

  it("lets the guest correct a fresh request rejected before publication", async () => {
    server({ "/properties/get": () => ok(listing), "/bookings/request": () => fail(422, "VALIDATION_ERROR", "Please review your dates") });
    open(); await confirm();
    await userEvent.click(screen.getByRole("button", { name: "Request to book" }));
    expect(await screen.findByRole("heading", { name: "Review your trip" })).toHaveFocus();
    expect(screen.getByRole("alert")).toHaveTextContent("Please review your dates");
    expect(screen.getByLabelText(/Check-in/)).toBeEnabled();
  });

  it("does not let a late response overwrite a newer saved booking", async () => {
    server({ "/properties/get": () => ok(listing) });
    const initial = fetch;
    let finish!: (r: Response) => void;
    vi.stubGlobal("fetch", vi.fn((path, init) => path === "/bookings/request" ? new Promise<Response>(resolve => { finish = resolve; }) : initial(path, init)));
    const view = open(); await confirm();
    await userEvent.click(screen.getByRole("button", { name: "Request to book" }));
    view.unmount();
    const newer = { key: "newer-request-key", request: { ...trip, check_in: "2099-07-01", check_out: "2099-07-04" } };
    const storageKey = "airbnb-prototype.booking:guest-1:property-1";
    sessionStorage.setItem(storageKey, JSON.stringify(newer));
    await act(async () => finish(new Response(JSON.stringify({ data: { reservation_id: "old-reservation" } }))));
    expect(JSON.parse(sessionStorage.getItem(storageKey)!)).toEqual(newer);
  });

  it("offers a safe retry when a request stalls", async () => {
    server({ "/properties/get": () => ok(listing) });
    const initial = fetch;
    vi.stubGlobal("fetch", vi.fn((path, init) => path === "/bookings/request" ? new Promise<Response>((_, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
    }) : initial(path, init)));
    open(); await confirm();
    vi.useFakeTimers();
    await act(async () => screen.getByRole("button", { name: "Request to book" }).click());
    await act(async () => vi.advanceTimersByTimeAsync(15000));
    expect(screen.getByText("The connection is taking too long. Please try again.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry request" })).toBeEnabled();
  });
});

describe("instant-book wording", () => {
  it("tells the guest an instant-book stay needs no host approval, and a normal one does", async () => {
    server({ "/properties/get": () => ok({ ...listing, instant_book: true }) });
    const view = open(); await confirm();
    expect(screen.getByText(/confirms right away/)).toBeInTheDocument();
    expect(screen.queryByText(/confirmed only after the host approves/)).not.toBeInTheDocument();
    view.unmount(); sessionStorage.clear(); signedIn();
    server({ "/properties/get": () => ok(listing) });
    open(); await confirm();
    expect(screen.getByText(/confirmed only after the host approves/)).toBeInTheDocument();
  });

  it("says no host was involved when the history shows an instant-book confirmation", async () => {
    const instant = { ...reservation, status: "CONFIRMED", history: [{ to_status: "CONFIRMED", reason: "INSTANT_BOOK" }] };
    server({ "/bookings/get": () => ok(instant) });
    const view = open("/trips/reservation-1");
    expect(await screen.findByText("Your stay is confirmed")).toBeInTheDocument();
    expect(screen.getByText(/no host approval was needed/)).toBeInTheDocument();
    expect(screen.queryByText(/Your host approved/)).not.toBeInTheDocument();
    view.unmount();
    server({ "/bookings/get": () => ok({ ...reservation, status: "CONFIRMED", history: [{ to_status: "PENDING", reason: null }, { to_status: "CONFIRMED", reason: null }] }) });
    open("/trips/reservation-1");
    expect(await screen.findByText(/Your host approved the request/)).toBeInTheDocument();
  });
});

describe("why a reservation ended (ui-spec 8.1)", () => {
  async function shows(over: object, text: RegExp) {
    server({ "/bookings/get": () => ok({ ...reservation, ...over }) });
    const view = open("/trips/reservation-1");
    expect(await screen.findByText(text)).toBeInTheDocument();
    view.unmount();
  }
  it("shows the host's own words, or that the dates were taken, for a declined request", async () => {
    await shows({ status: "DECLINED", history: [{ to_status: "PENDING", reason: null }, { to_status: "DECLINED", reason: "I am repainting that week" }] }, /Reason from your host: I am repainting that week/);
    await shows({ status: "DECLINED", history: [{ to_status: "DECLINED", reason: "DATES_NO_LONGER_AVAILABLE" }] }, /The dates were taken by another booking\./);
    server({ "/bookings/get": () => ok({ ...reservation, status: "DECLINED", history: [{ to_status: "DECLINED", reason: "HOST_DECLINED" }] }) });
    open("/trips/reservation-1");
    expect(await screen.findByText("The host couldn’t accept this trip")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Reason from your host|HOST_DECLINED/); // no reason given: say nothing extra
  });
  it("says who cancelled and why", async () => {
    await shows({ status: "CANCELLED", cancelled_by: "guest", cancellation_reason: "Plans changed" }, /Cancelled by you\. Reason: Plans changed/);
    await shows({ status: "CANCELLED", cancelled_by: "host", cancellation_reason: "Burst pipe" }, /Cancelled by your host\. Reason: Burst pipe/);
    await shows({ status: "CANCELLED", cancelled_by: "guest", cancellation_reason: null }, /^Cancelled by you\.$/);
  });
});

describe("no raw database values are ever shown (REQ-UI-05)", () => {
  const RAW = /\b(PROCESSING|PENDING|CONFIRMED|DECLINED|REJECTED|CANCELLED|EXPIRED|HOST_DECLINED|DATES_NO_LONGER_AVAILABLE|DATES_UNAVAILABLE|INSTANT_BOOK|CAPACITY_EXCEEDED|PROPERTY_INACTIVE|PROPERTY_NOT_FOUND|DUPLICATE_REQUEST|INVALID_AI_APPROVAL)\b/;
  const cases: [string, object][] = [
    ["PROCESSING", {}],
    ["PENDING", { history: [{ to_status: "PENDING", reason: null }] }],
    ["CONFIRMED", { history: [{ to_status: "CONFIRMED", reason: "INSTANT_BOOK" }] }],
    ["DECLINED", { history: [{ to_status: "DECLINED", reason: "DATES_NO_LONGER_AVAILABLE" }] }],
    ["DECLINED", { history: [{ to_status: "DECLINED", reason: "HOST_DECLINED" }] }],
    ["REJECTED", { price_breakdown: {}, history: [{ to_status: "REJECTED", reason: "DATES_UNAVAILABLE" }] }],
    ["REJECTED", { price_breakdown: {}, history: [{ to_status: "REJECTED", reason: "SOME_NEW_CODE" }] }],
    ["CANCELLED", { cancelled_by: "host", cancellation_reason: "Burst pipe" }],
    ["EXPIRED", {}],
  ];
  it.each(cases)("the status page for %s shows words, not database values", async (status, over) => {
    server({ "/bookings/get": () => ok({ ...reservation, status, ...over }) });
    open("/trips/reservation-1");
    await screen.findByRole("heading", { level: 1 });
    await waitFor(() => expect(screen.getByText(/Reservation reference/)).toBeInTheDocument());
    expect(document.body.textContent).not.toMatch(RAW);
    expect(document.body.textContent).not.toMatch(/SOME_NEW_CODE/); // an unknown code gets the generic sentence
  });
  it("the booking page shows no database values on any step", async () => {
    server({ "/properties/get": () => ok({ ...listing, instant_book: true }) });
    open();
    await screen.findByRole("heading", { name: "Review your trip" });
    expect(document.body.textContent).not.toMatch(RAW);
    await confirm();
    expect(document.body.textContent).not.toMatch(RAW);
  });
});

describe("reservation status", () => {
  it("offers a read retry when the status service stalls", async () => {
    vi.stubGlobal("fetch", vi.fn((_, init) => new Promise<Response>((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
    })));
    vi.useFakeTimers();
    await act(async () => { open("/trips/reservation-1"); });
    await act(async () => vi.advanceTimersByTimeAsync(15000));
    expect(screen.getByText("The connection is taking too long. Please try again.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
  });

  it("waits through asynchronous 404 then shows the rejection reason without an empty price", async () => {
    let calls = 0;
    server({ "/bookings/get": () => ++calls === 1 ? fail(404, "RESERVATION_NOT_FOUND", "Still processing") : ok({ ...reservation, status: "REJECTED", price_breakdown: {}, history: [{ to_status: "REJECTED", reason: "DATES_UNAVAILABLE" }] }) });
    open("/trips/reservation-1");
    expect(await screen.findByText("Checking your request")).toBeInTheDocument();
    expect(await screen.findByText("These dates just got booked", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.queryByText(/NaN/)).not.toBeInTheDocument();
    expect(screen.queryByText("REJECTED")).not.toBeInTheDocument();
  });

  it("refreshes pending requests until approved, and stops polling when unmounted", async () => {
    server({ "/bookings/get": () => ok(reservation) });
    const view = open("/trips/reservation-1");
    await screen.findByText("Waiting for your host");
    vi.useFakeTimers();
    // Retry starts a fresh polling cycle under the controlled clock.
    await act(async () => screen.getByRole("button", { name: "Refresh status" }).click());
    server({ "/bookings/get": () => ok({ ...reservation, status: "CONFIRMED" }) });
    await act(async () => vi.advanceTimersByTimeAsync(5000));
    expect(screen.getByText("Your stay is confirmed")).toBeInTheDocument();
    view.unmount();
    const count = vi.mocked(fetch).mock.calls.length;
    await act(async () => vi.advanceTimersByTimeAsync(10000));
    expect(vi.mocked(fetch).mock.calls).toHaveLength(count);
  });

  it("offers a read-only retry after service errors", async () => {
    server({ "/bookings/get": () => fail(503, "UNAVAILABLE", "Booking service unavailable") });
    open("/trips/reservation-1");
    await screen.findByText("Booking service unavailable");
    server({ "/bookings/get": () => ok({ ...reservation, status: "DECLINED" }) });
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("The host couldn’t accept this trip")).toBeInTheDocument();
    await waitFor(() => expect(vi.mocked(fetch).mock.calls.every(([path]) => path === "/bookings/get")).toBe(true));
  });

  it("cancels scheduled polling when leaving a pending reservation", async () => {
    server({ "/bookings/get": () => ok(reservation) });
    const view = open("/trips/reservation-1");
    await screen.findByText("Waiting for your host");
    vi.useFakeTimers();
    await act(async () => screen.getByRole("button", { name: "Refresh status" }).click());
    const count = vi.mocked(fetch).mock.calls.length;
    view.unmount();
    await act(async () => vi.advanceTimersByTimeAsync(15000));
    expect(vi.mocked(fetch).mock.calls).toHaveLength(count);
  });
});
