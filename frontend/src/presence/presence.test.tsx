import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { ViewerCount } from "./ViewerCount";
class Socket {
  static instances: Socket[] = [];
  readyState = 0;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  sent: object[] = [];
  constructor() { Socket.instances.push(this); }
  send(text: string) { this.sent.push(JSON.parse(text)); }
  close() { this.readyState = 3; this.onclose?.(); }
  open() { this.readyState = 1; this.onopen?.(); }
  receive(frame: object) { this.onmessage?.({ data: JSON.stringify(frame) }); }
}
function mount(propertyId = "property-1") {
  return render(<AuthProvider><ViewerCount propertyId={propertyId} /></AuthProvider>);
}
beforeEach(() => {
  vi.useFakeTimers(); Socket.instances = []; vi.stubGlobal("WebSocket", Socket);
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now()+60000, user: { id: "guest-1", role: "guest" } }));
});
afterEach(() => vi.useRealTimers());
it("joins, refreshes membership, displays server guest count and leaves on unmount", () => {
  const view = mount(); const ws = Socket.instances[0];
  act(() => ws.open());
  expect(ws.sent).toEqual([{ action: "presence_join", property_id: "property-1" }]);
  act(() => ws.receive({ type: "presence", channel: "property:property-1", data: { count: 2 } }));
  expect(screen.getByText("2 guests viewing · including you")).toBeInTheDocument();
  act(() => vi.advanceTimersByTime(15000));
  expect(ws.sent).toHaveLength(2);
  view.unmount();
  expect(ws.sent.at(-1)).toEqual({ action: "presence_leave", property_id: "property-1" });
});
it("hides stale/error counts and rejoins after reconnect", () => {
  mount(); const ws = Socket.instances[0]; act(() => ws.open());
  act(() => ws.receive({ type: "presence", channel: "property:property-1", data: { count: 1 } }));
  expect(screen.getByText("1 guest viewing · including you")).toBeInTheDocument();
  act(() => vi.advanceTimersByTime(5000));
  expect(screen.queryByText(/guest viewing/)).not.toBeInTheDocument();
  act(() => ws.receive({ type: "presence", channel: "property:property-1", data: { count: 1 } }));
  act(() => ws.receive({ type: "error", code: "PRESENCE_UNAVAILABLE", channel: "property:property-1" }));
  expect(screen.queryByText(/guest viewing/)).not.toBeInTheDocument();
  act(() => ws.close()); act(() => vi.advanceTimersByTime(1000));
  const next = Socket.instances[1]; act(() => next.open());
  expect(next.sent).toEqual([{ action: "presence_join", property_id: "property-1" }]);
  act(() => next.receive({ type: "presence", channel: "property:other", data: { count: 9 } }));
  expect(screen.queryByText(/guests viewing/)).not.toBeInTheDocument();
});
