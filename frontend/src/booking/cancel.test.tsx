import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import { axe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { ProtectedRoute, RoleGuard } from "../auth/guards";
import { fail, log, ok, server } from "../test/helpers";
import { BookingStatusPage } from "./BookingStatusPage";
import { cancelDeadline, GuestCancel, readCancel } from "./GuestCancel";

const base = {
  property_id: "property-1", reservation_id: "reservation-1", check_in: "2099-06-10", check_out: "2099-06-13", guest_count: 2,
  guest_message: null, price_breakdown: {}, history: [],
};
const pending = { ...base, status: "PENDING" };
const confirmed = { ...base, status: "CONFIRMED" };
const cancelled = { ...base, status: "CANCELLED", cancelled_by: "guest" };

function open(role = "guest") {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 600000, user: { id: `${role}-1`, role } }));
  return render(<AuthProvider><MemoryRouter initialEntries={["/trips/reservation-1"]}><Routes>
    <Route element={<ProtectedRoute />}><Route element={<RoleGuard role="guest" />}>
      <Route path="/trips/:reservationId" element={<BookingStatusPage />} />
    </Route></Route>
  </Routes></MemoryRouter></AuthProvider>);
}

function recordingFetch(answers: ((body: any) => { status?: number; body: unknown })[], current: () => unknown) {
  const sent: { path: string; key: string | null; body: any }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (path: string, init: RequestInit) => {
    const body = init.body === undefined ? {} : JSON.parse(String(init.body));
    const key = (init.headers as Record<string, string>)["Idempotency-Key"] ?? null;
    sent.push({ path, key, body });
    const out: { status?: number; body: unknown } = path === "/bookings/cancel" ? answers.shift()!(body) : ok(current());
    return new Response(JSON.stringify(out.body), { status: out.status ?? 200 });
  }));
  return sent;
}

beforeEach(() => sessionStorage.clear());

it("withdraws a pending request with an optional reason and shows the cancelled status", async () => {
  let state: object = pending;
  server({
    "/bookings/get": () => ok(state),
    "/bookings/cancel": body => { state = { ...cancelled, cancellation_reason: body.reason }; return ok(state); },
  });
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Cancel request" }));
  await userEvent.type(screen.getByLabelText("Reason (optional)"), "Plans changed");
  await userEvent.click(screen.getByRole("button", { name: "Yes, cancel my request" }));
  expect(await screen.findByText("This reservation was cancelled")).toBeInTheDocument();
  expect(log.calls.find(call => call.path === "/bookings/cancel")?.body).toEqual({ reservation_id: "reservation-1", reason: "Plans changed" });
  expect(screen.queryByRole("button", { name: "Cancel request" })).not.toBeInTheDocument();
});

it("cancels a confirmed stay without a reason and asks for confirmation first", async () => {
  let state: object = confirmed;
  server({ "/bookings/get": () => ok(state), "/bookings/cancel": () => { state = cancelled; return ok(state); } });
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Cancel stay" }));
  expect(screen.getByLabelText("Reason (optional)")).toHaveFocus();
  await userEvent.click(screen.getByRole("button", { name: "Keep it" }));
  expect(screen.getByRole("button", { name: "Cancel stay" })).toHaveFocus();
  expect(log.calls.filter(call => call.path === "/bookings/cancel")).toHaveLength(0);
  await userEvent.click(screen.getByRole("button", { name: "Cancel stay" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, cancel my stay" }));
  expect(await screen.findByText("This reservation was cancelled")).toBeInTheDocument();
  expect(log.calls.find(call => call.path === "/bookings/cancel")?.body).toEqual({ reservation_id: "reservation-1" });
});

it("retries a cancellation that could not free the nights with the same key until it finishes", async () => {
  let state: object = confirmed;
  const sent = recordingFetch([
    () => fail(503, "DEPENDENCY_UNAVAILABLE", "The reservation is cancelled, but freeing its nights failed. Repeat the same request to finish."),
    () => { state = cancelled; return ok(cancelled); },
  ], () => state);
  const view = open();
  await userEvent.click(await screen.findByRole("button", { name: "Cancel stay" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, cancel my stay" }));
  expect(await screen.findByText(/freeing its nights failed/)).toBeInTheDocument();
  expect(readCancel("guest-1", "reservation-1")).not.toBeNull();
  state = cancelled;
  view.unmount();
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Finish cancelling" }));
  await waitFor(() => expect(readCancel("guest-1", "reservation-1")).toBeNull());
  const attempts = sent.filter(call => call.path === "/bookings/cancel");
  expect(attempts).toHaveLength(2);
  expect(attempts[0].key).toBeTruthy();
  expect(attempts[1].key).toBe(attempts[0].key);
  expect(attempts[1].body).toEqual(attempts[0].body);
});

it("explains the closed cancellation window from the server", async () => {
  server({
    "/bookings/get": () => ok(confirmed),
    "/bookings/cancel": () => fail(422, "CANCELLATION_WINDOW_CLOSED", "A confirmed stay can be cancelled until 48 hours before check-in"),
  });
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Cancel stay" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, cancel my stay" }));
  expect(await screen.findByText(/can be cancelled online until 48 hours before check-in/)).toBeInTheDocument();
  expect(readCancel("guest-1", "reservation-1")).toBeNull();
});

it("reloads the reservation when the host decided first", async () => {
  let state: object = pending;
  server({
    "/bookings/get": () => ok(state),
    "/bookings/cancel": () => { state = confirmed; return fail(409, "INVALID_STATE_TRANSITION", "Reservation is CONFIRMED"); },
  });
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Cancel request" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, cancel my request" }));
  expect(await screen.findByText("Your stay is confirmed")).toBeInTheDocument();
  expect(await screen.findByText(/changed before your cancellation arrived/)).toBeInTheDocument();
});

it("hides cancellation for finished, declined and past stays", async () => {
  for (const state of [cancelled, { ...base, status: "DECLINED" }, { ...confirmed, check_in: "2020-01-01", check_out: "2020-01-03" }]) {
    sessionStorage.clear();
    server({ "/bookings/get": () => ok(state), "/reviews/get": () => ok(null), "/reviews/byProperty": () => ok([]) });
    const view = open();
    await screen.findByText("Reservation reference: reservation-1");
    await waitFor(() => expect(log.calls.some(call => call.path === "/bookings/get")).toBe(true));
    expect(screen.queryByRole("heading", { name: /Cancel this/ })).not.toBeInTheDocument();
    view.unmount();
  }
});

it("shows the free-cancellation deadline and closes the button inside 48 hours", () => {
  expect(cancelDeadline("2099-06-10").toISOString()).toBe("2099-06-08T00:00:00.000Z");
  const early = render(<GuestCancel reservation={confirmed as never} guestId="guest-1" now={() => new Date("2099-06-07T23:59:00Z")} onCancelled={() => undefined} />);
  expect(screen.getByRole("button", { name: "Cancel stay" })).toBeInTheDocument();
  expect(screen.getByText(/Free cancellation until Jun 8, 2099/)).toBeInTheDocument();
  early.unmount();
  render(<GuestCancel reservation={confirmed as never} guestId="guest-1" now={() => new Date("2099-06-08T00:01:00Z")} onCancelled={() => undefined} />);
  expect(screen.queryByRole("button", { name: "Cancel stay" })).not.toBeInTheDocument();
  expect(screen.getByText(/Free cancellation ended on Jun 8, 2099/)).toBeInTheDocument();
});

it("has no accessibility violations with the cancel form open", async () => {
  server({ "/bookings/get": () => ok(pending) });
  const { container } = open();
  await userEvent.click(await screen.findByRole("button", { name: "Cancel request" }));
  expect((await axe(container)).violations).toEqual([]);
});

it("links the reservation's trace ID to the trace explorer", async () => {
  server({ "/bookings/get": () => ok({ ...pending, trace_id: "trace-abc-123" }) });
  open();
  const link = await screen.findByRole("link", { name: "trace-abc-123" });
  expect(link).toHaveAttribute("href", "/ops/trace/trace-abc-123");
});

it("shows no trace line when the reservation has no trace ID", async () => {
  server({ "/bookings/get": () => ok(pending) });
  open();
  await screen.findByText("Reservation reference: reservation-1");
  expect(screen.queryByText(/Trace ID/)).not.toBeInTheDocument();
});
