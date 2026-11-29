import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { ok, server } from "../test/helpers";
import { ToastProvider } from "../ui/Toast";
import { PropertyDetailPage } from "./PropertyDetailPage";

class Socket {
  static all: Socket[] = [];
  readyState = 0;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  sent: { action: string; property_id?: string }[] = [];
  constructor() { Socket.all.push(this); }
  send(raw: string) { this.sent.push(JSON.parse(raw)); }
  close() { this.readyState = 3; this.onclose?.(); }
  open() { this.readyState = 1; this.onopen?.(); }
  receive(frame: object) { this.onmessage?.({ data: JSON.stringify(frame) }); }
}

function mount(role?: "guest" | "host") {
  if (role) sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({
    token: "test-token", expiresAt: Date.now() + 3600000, user: { id: `${role}-1`, role },
  }));
  return render(<MemoryRouter initialEntries={["/property/property-1?check_in=2099-06-01&check_out=2099-06-04"]}>
    <AuthProvider><ToastProvider>
      <Link to="/property/property-2">Another stay</Link>
      <Routes><Route path="/property/:propertyId" element={<PropertyDetailPage />} /></Routes>
    </ToastProvider></AuthProvider>
  </MemoryRouter>);
}

async function presence(propertyId: string) {
  await waitFor(() => {
    act(() => Socket.all.filter(socket => socket.readyState === 0).forEach(socket => socket.open()));
    expect(Socket.all.some(socket => socket.sent.some(frame => frame.action === "presence_join" && frame.property_id === propertyId))).toBe(true);
  });
  return Socket.all.find(socket => socket.sent.some(frame => frame.action === "presence_join" && frame.property_id === propertyId))!;
}

beforeEach(() => {
  sessionStorage.clear(); Socket.all = []; vi.stubGlobal("WebSocket", Socket);
  server({
    "/properties/get": body => ok({ property_id: body.property_id, host_id: "host-1", title: `Garden ${body.property_id}`, description: "A quiet stay", property_type: "CABIN", city: "San Jose", state: "CA", country: "US", capacity: 4, bedrooms: 2, bathrooms: 1, nightly_price: 120, cleaning_fee: 30, rating: 0, review_count: 0, amenities: [], images: [], status: "ACTIVE", instant_book: false }),
    "/properties/availability": () => ok({ is_available: true, conflicting_nights: [], availability_version: 1 }),
    "/hosts/get": () => ok({ host_id: "host-1", name: "Morgan" }),
    "/reviews/byProperty": () => ({ body: { data: [], summary: { count: 0, average: null }, page: { page: 1, page_size: 5, total: 0 } } }),
  });
});
afterEach(() => vi.unstubAllGlobals());

it("joins the listing, displays server viewers, and keeps booking usable during a presence outage", async () => {
  const view = mount("guest");
  await screen.findByText("These dates are available.");
  const socket = await presence("property-1");
  act(() => socket.receive({ type: "presence", channel: "property:property-1", data: { count: 2 } }));
  expect(screen.getByText("2 guests viewing · including you")).toBeInTheDocument();
  act(() => socket.receive({ type: "error", channel: "property:property-1", code: "PRESENCE_UNAVAILABLE" }));
  expect(screen.queryByText(/guests viewing/)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Request to book" })).toBeEnabled();
  view.unmount();
  expect(socket.sent.at(-1)).toEqual({ action: "presence_leave", property_id: "property-1" });
});

it("leaves the old listing when navigating to another property", async () => {
  mount("guest");
  const first = await presence("property-1");
  act(() => first.receive({ type: "presence", channel: "property:property-1", data: { count: 2 } }));
  await userEvent.click(screen.getByRole("link", { name: "Another stay" }));
  await screen.findByRole("heading", { name: "Garden property-2", level: 1 });
  const second = await presence("property-2");
  expect(first.sent.at(-1)).toEqual({ action: "presence_leave", property_id: "property-1" });
  expect(first.readyState).toBe(3);
  expect(screen.queryByText(/guests viewing/)).not.toBeInTheDocument();
  act(() => second.receive({ type: "presence", channel: "property:property-2", data: { count: 1 } }));
  expect(screen.getByText("1 guest viewing · including you")).toBeInTheDocument();
});

it.each([undefined, "host"] as const)("does not register presence for %s visitors", async role => {
  mount(role);
  await screen.findByRole("heading", { name: "Garden property-1", level: 1 });
  act(() => Socket.all.forEach(socket => socket.open()));
  expect(Socket.all.flatMap(socket => socket.sent).some(frame => frame.action === "presence_join")).toBe(false);
  expect(screen.queryByText(/viewing · including you/)).not.toBeInTheDocument();
});
