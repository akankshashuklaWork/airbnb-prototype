// US-23: the guest's pages follow the booking and the nights live (REQ-RT-01), through the realtime gateway's pushes.
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { ProtectedRoute, RoleGuard } from "../auth/guards";
import { log, ok, server } from "../test/helpers";
import { BookingPage } from "./BookingPage";
import { BookingStatusPage } from "./BookingStatusPage";
import { estimatePrice } from "./booking";

const listing = { property_id: "property-1", title: "Garden apartment", city: "San Jose", state: "CA", capacity: 4, nightly_price: 100, cleaning_fee: 25, status: "ACTIVE", images: [] };
const trip = { property_id: "property-1", check_in: "2099-06-01", check_out: "2099-06-04", guest_count: 2 };
const reservation = { ...trip, reservation_id: "reservation-1", status: "PENDING", guest_message: null, price_breakdown: { ...estimatePrice(3, 110, 25) }, history: [] };
const entry = "/book/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2";

class Sock {
  static all: Sock[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  sent: object[] = [];
  readyState = 0;
  constructor(readonly url: string) { Sock.all.push(this); }
  send(data: string) { this.sent.push(JSON.parse(data)); }
  close() {}
  open() { this.readyState = 1; act(() => this.onopen?.()); }
  push(frame: object) { act(() => this.onmessage?.({ data: JSON.stringify(frame) })); }
}
const open = (path: string) => render(<AuthProvider><MemoryRouter initialEntries={[path]}><Routes>
  <Route element={<ProtectedRoute />}><Route element={<RoleGuard role="guest" />}>
    <Route path="/book/:propertyId" element={<BookingPage />} />
    <Route path="/trips/:reservationId" element={<BookingStatusPage />} />
  </Route></Route>
</Routes></MemoryRouter></AuthProvider>);
const reads = () => log.calls.filter(call => call.path === "/bookings/get").length;
const changed = (action: string, start: string, end: string) => ({ type: "availability.changed", channel: "property:property-1", data: { start_date: start, end_date: end, action, availability_version: 3 } });

beforeEach(() => {
  Sock.all = [];
  vi.stubGlobal("WebSocket", Sock);
  sessionStorage.clear();
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 600000, user: { id: "guest-1", role: "guest" } }));
});
afterEach(() => vi.unstubAllGlobals());

describe("the status page follows the booking live", () => {
  it("re-reads the reservation the moment a push for it arrives, with no refresh and no waiting for the poll", async () => {
    let current: object = reservation;
    server({ "/bookings/get": () => ok(current) });
    open("/trips/reservation-1");
    expect(await screen.findByText("Waiting for your host")).toBeInTheDocument();
    const socket = Sock.all.at(-1)!; socket.open();
    expect(socket.sent).toContainEqual({ action: "subscribe", channel: "user:guest-1" });
    current = { ...reservation, status: "CONFIRMED", history: [{ to_status: "CONFIRMED", reason: null }] };
    socket.push({ type: "booking.status", channel: "user:guest-1", data: { reservation_id: "reservation-1", property_id: "property-1", status: "CONFIRMED" } });
    expect(await screen.findByText("Your stay is confirmed")).toBeInTheDocument(); // PENDING polls every 5 s: this came from the push
  });

  it("ignores a push about another reservation, and anything that is not a booking status", async () => {
    server({ "/bookings/get": () => ok(reservation) });
    open("/trips/reservation-1");
    await screen.findByText("Waiting for your host");
    const socket = Sock.all.at(-1)!; socket.open();
    const before = reads();
    socket.push({ type: "booking.status", channel: "user:guest-1", data: { reservation_id: "reservation-OTHER", property_id: "property-1", status: "CONFIRMED" } });
    socket.push({ type: "message.new", channel: "user:guest-1", data: { thread_id: "t" } });
    await act(async () => {});
    expect(reads()).toBe(before);
  });

  it("does not take the pushed status as the answer: what it shows is what the server returns", async () => {
    server({ "/bookings/get": () => ok(reservation) }); // the server still says PENDING
    open("/trips/reservation-1");
    await screen.findByText("Waiting for your host");
    const socket = Sock.all.at(-1)!; socket.open();
    socket.push({ type: "booking.status", channel: "user:guest-1", data: { reservation_id: "reservation-1", property_id: "property-1", status: "CONFIRMED" } });
    await act(async () => {});
    expect(screen.queryByText("Your stay is confirmed")).not.toBeInTheDocument();
    expect(screen.getByText("Waiting for your host")).toBeInTheDocument();
  });
});

describe("the booking page warns when the chosen nights are taken meanwhile", () => {
  const warning = /Some of these nights were just taken/;
  async function ready() {
    server({ "/properties/get": () => ok(listing) });
    open(entry);
    await screen.findByRole("heading", { name: "Review your trip" });
    // Availability and presence use independent sockets, and the second one is created a moment after the heading shows:
    // wait for both, or the late one is never opened and its join is never sent (this test failed that way now and then).
    await waitFor(() => expect(Sock.all.length).toBeGreaterThanOrEqual(2));
    // Select by the actual subscription.
    Sock.all.forEach(socket => socket.open());
    return Sock.all.find(socket => socket.sent.some(frame =>
      (frame as { action?: string }).action === "subscribe"))!;
  }

  it("watches the listing's property channel", async () => {
    const socket = await ready();
    expect(socket.sent).toContainEqual({ action: "subscribe", channel: "property:property-1" });
  });

  it("keeps availability warnings working while presence becomes unavailable", async () => {
    const availability = await ready();
    const presence = Sock.all.find(socket => socket.sent.some(frame =>
      (frame as { action?: string }).action === "presence_join"))!;
    presence.push({ type: "presence", channel: "property:property-1", data: { count: 2 } });
    expect(screen.getByText("2 guests viewing · including you")).toBeInTheDocument();
    presence.push({ type: "error", channel: "property:property-1", code: "PRESENCE_UNAVAILABLE" });
    expect(screen.queryByText("2 guests viewing · including you")).not.toBeInTheDocument();
    availability.push(changed("RESERVE", "2099-06-02", "2099-06-05"));
    expect(await screen.findByRole("alert")).toHaveTextContent(warning);
  });

  it("shows an alert when somebody reserves or the host blocks nights that overlap the chosen ones", async () => {
    const socket = await ready();
    expect(screen.queryByText(warning)).not.toBeInTheDocument();
    socket.push(changed("RESERVE", "2099-06-02", "2099-06-05"));
    expect(await screen.findByRole("alert")).toHaveTextContent(warning);
  });

  it("stays quiet for nights that do not overlap, including nights that start the day the stay ends", async () => {
    const socket = await ready();
    socket.push(changed("RESERVE", "2099-06-04", "2099-06-06")); // check-out day is free for the next guest
    socket.push(changed("BLOCK", "2099-05-20", "2099-06-01")); // the night before check-in
    await act(async () => {});
    expect(screen.queryByText(warning)).not.toBeInTheDocument();
  });

  it("clears the alert when those nights are released or unblocked again", async () => {
    const socket = await ready();
    socket.push(changed("BLOCK", "2099-06-01", "2099-06-03"));
    expect(await screen.findByText(warning)).toBeInTheDocument();
    socket.push(changed("UNBLOCK", "2099-06-01", "2099-06-03"));
    await act(async () => {});
    expect(screen.queryByText(warning)).not.toBeInTheDocument();
  });

  it("judges the CURRENT dates: moving the stay off the taken nights clears the alert, moving back shows it again", async () => {
    const socket = await ready();
    socket.push(changed("RESERVE", "2099-06-02", "2099-06-05"));
    expect(await screen.findByText(warning)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Check-in/), { target: { value: "2099-08-01" } });
    fireEvent.change(screen.getByLabelText(/Check-out/), { target: { value: "2099-08-03" } });
    expect(screen.queryByText(warning)).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Check-in/), { target: { value: "2099-06-01" } });
    fireEvent.change(screen.getByLabelText(/Check-out/), { target: { value: "2099-06-04" } });
    expect(screen.getByText(warning)).toBeInTheDocument();
  });
});
