import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "../auth/AuthContext";
import { type Reservation } from "../booking/booking";
import { BookingStatusPage } from "../booking/BookingStatusPage";
import { fail, log, ok, server } from "../test/helpers";
import { ReviewPanel } from "./ReviewPanel";
import { PropertyReviewsPage } from "./PropertyReviewsPage";

const stay: Reservation = { reservation_id: "stay-1", property_id: "place-1", guest_id: "guest-1", check_in: "2025-06-01", check_out: "2025-06-04", guest_count: 2, status: "CONFIRMED", price_breakdown: {}, history: [] };
const review = { review_id: "review-1", reservation_id: "stay-1", property_id: "place-1", guest_id: "guest-1", host_id: "host-1", rating: 5, review_text: "A peaceful place to stay.", created_datetime: "2025-06-05T10:00:00Z", response_text: null, response_datetime: null };
const paged = (data: unknown[], page = 1, total = data.length) => ({ body: { data, page: { page, page_size: 5, total }, summary: { count: total, average: total ? 4.5 : 0 } } });
function signIn(role = "guest", id = `${role}-1`) {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 600000, user: { id, role } }));
}
function mountTrip(reservation = stay, extra?: React.ReactNode) {
  return render(<AuthProvider><MemoryRouter><ReviewPanel reservation={reservation} />{extra}</MemoryRouter></AuthProvider>);
}
function mountPublic() {
  return render(<AuthProvider><MemoryRouter initialEntries={["/property/place-1/reviews"]}><Routes><Route path="/property/:propertyId/reviews" element={<PropertyReviewsPage />} /></Routes></MemoryRouter></AuthProvider>);
}
beforeEach(() => {
  sessionStorage.clear(); signIn();
  server({ "/reviews/byProperty": () => paged([]), "/properties/get": () => ok({ property_id: "place-1", title: "Garden apartment", host_id: "host-1" }) });
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

it("finds a trip's persisted review beyond page one, even after cancellation", async () => {
  server({ "/reviews/byProperty": body => paged(body.page === 1 ? [{ ...review, review_id: "other", reservation_id: "other" }] : [review], body.page, 6) });
  mountTrip({ ...stay, status: "CANCELLED" });
  expect(await screen.findByText(review.review_text)).toBeInTheDocument();
  expect(log.calls.filter(c => c.path === "/reviews/byProperty").map(c => c.body.page)).toEqual([1, 2]);
  expect(screen.queryByRole("button", { name: "Publish review" })).not.toBeInTheDocument();
});

it("submits the owning guest's rating/text and shows the saved review after refresh", async () => {
  let saved = false;
  server({ "/reviews/byProperty": () => paged(saved ? [review] : []), "/reviews/create": () => { saved = true; return ok(review); } });
  const view = mountTrip();
  await userEvent.selectOptions(await screen.findByLabelText("Rating"), "5");
  await userEvent.type(screen.getByRole("textbox", { name: "Your review" }), review.review_text);
  expect(screen.getByRole("textbox", { name: "Your review" })).toHaveAttribute("maxLength", "4000");
  await userEvent.click(screen.getByRole("button", { name: "Publish review" }));
  expect(await screen.findByText(review.review_text)).toBeInTheDocument();
  expect(screen.queryByRole("textbox", { name: "Your review" })).not.toBeInTheDocument();
  expect(log.calls.find(c => c.path === "/reviews/create")?.body).toEqual({ reservation_id: "stay-1", rating: 5, review_text: review.review_text });
  view.unmount(); mountTrip();
  expect(await screen.findByText(review.review_text)).toBeInTheDocument();
});

it("keeps failed input, rejects blank text and recovers a duplicate from persisted state", async () => {
  let attempts = 0;
  server({ "/reviews/byProperty": () => paged(attempts > 1 ? [review] : []), "/reviews/create": () => ++attempts === 1 ? fail(503, "UNAVAILABLE", "Please retry your review") : fail(409, "ALREADY_REVIEWED", "Already reviewed") });
  mountTrip();
  const rating = await screen.findByLabelText("Rating");
  await userEvent.click(screen.getByRole("button", { name: "Publish review" }));
  expect(rating).toHaveAttribute("aria-invalid", "true");
  expect(rating).toHaveAccessibleDescription("Choose a rating from 1 to 5.");
  await userEvent.selectOptions(rating, "5");
  expect(rating).not.toHaveAttribute("aria-invalid", "true");
  fireEvent.change(screen.getByRole("textbox", { name: "Your review" }), { target: { value: "  " } });
  await userEvent.click(screen.getByRole("button", { name: "Publish review" }));
  expect(attempts).toBe(0);
  expect(screen.getByRole("textbox", { name: "Your review" })).toHaveAttribute("aria-invalid", "true");
  expect(screen.getByRole("textbox", { name: "Your review" })).toHaveAccessibleDescription(/Your review will be public.*4,000 characters.*Write your review before publishing/);
  fireEvent.change(screen.getByRole("textbox", { name: "Your review" }), { target: { value: review.review_text } });
  await userEvent.click(screen.getByRole("button", { name: "Publish review" }));
  expect(await screen.findByText("Please retry your review")).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "Your review" })).toHaveValue(review.review_text);
  await userEvent.click(screen.getByRole("button", { name: "Publish review" }));
  expect(await screen.findByText(review.review_text)).toBeInTheDocument();
  expect(screen.queryByRole("textbox", { name: "Your review" })).not.toBeInTheDocument();
});

it.each(["PENDING", "CANCELLED"] as const)("does not offer a new review for a %s stay", async status => {
  mountTrip({ ...stay, status });
  expect(await screen.findByText(/Only confirmed stays/)).toBeInTheDocument();
  expect(screen.queryByRole("textbox", { name: "Your review" })).not.toBeInTheDocument();
});

it("uses the UTC checkout boundary and never offers another guest or host the form", async () => {
  vi.spyOn(Date.prototype, "toISOString").mockReturnValue("2026-11-28T00:30:00.000Z");
  const view = mountTrip({ ...stay, check_out: "2026-11-28" });
  expect(await screen.findByRole("textbox", { name: "Your review" })).toBeInTheDocument();
  view.unmount(); vi.restoreAllMocks();
  const future = mountTrip({ ...stay, check_out: "2099-01-01" });
  expect(await screen.findByText(/After check-out/)).toBeInTheDocument();
  future.unmount(); signIn("guest", "guest-2");
  const wrong = mountTrip();
  await waitFor(() => expect(screen.queryByText("Loading your review…")).not.toBeInTheDocument());
  expect(screen.queryByRole("textbox", { name: "Your review" })).not.toBeInTheDocument();
  wrong.unmount(); signIn("host"); mountTrip();
  await waitFor(() => expect(screen.queryByText("Loading your review…")).not.toBeInTheDocument());
  expect(screen.queryByRole("textbox", { name: "Your review" })).not.toBeInTheDocument();
});

it("offers retry on lookup failure without implying the stay has no review", async () => {
  let broken = true;
  server({ "/reviews/byProperty": () => broken ? fail(503, "UNAVAILABLE", "Reviews are unavailable") : paged([review]) });
  mountTrip();
  expect(await screen.findByText("Reviews are unavailable")).toBeInTheDocument();
  expect(screen.queryByRole("textbox", { name: "Your review" })).not.toBeInTheDocument();
  broken = false; await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText(review.review_text)).toBeInTheDocument();
});

it("reads public aggregate ratings, review pages and host replies without sign-in", async () => {
  sessionStorage.clear();
  server({ "/properties/get": () => ok({ title: "Garden apartment", host_id: "host-1" }), "/reviews/byProperty": body => paged([{ ...review, review_text: `Review page ${body.page}`, response_text: "Thank you for staying." }], body.page, 6) });
  mountPublic();
  expect(await screen.findByText("Review page 1")).toBeInTheDocument();
  expect(screen.getByText(/4.50 out of 5/)).toHaveTextContent("6 reviews");
  expect(screen.getByText("Thank you for staying.")).toBeInTheDocument();
  expect(screen.queryByLabelText("Your reply")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  expect(await screen.findByText("Review page 2")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
});

it("shows explicit empty and retry states without a fabricated average", async () => {
  const empty = mountPublic();
  expect(await screen.findByText("No reviews yet")).toBeInTheDocument();
  expect(screen.queryByText(/0.00 out of 5/)).not.toBeInTheDocument();
  empty.unmount();
  server({ "/properties/get": () => ok({ title: "Garden apartment" }), "/reviews/byProperty": () => fail(503, "UNAVAILABLE", "Review service unavailable") });
  mountPublic();
  expect(await screen.findByText("Review service unavailable")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Couldn’t load guest reviews", level: 2 })).toBeInTheDocument();
  expect(screen.queryByText("No reviews yet")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
});

it("allows only the property owner to reply and recovers an already saved reply", async () => {
  signIn("host");
  server({ "/properties/get": () => ok({ title: "Garden apartment", host_id: "host-1" }), "/reviews/byProperty": () => paged([review]), "/reviews/respond": () => fail(409, "ALREADY_RESPONDED", "Already replied"), "/reviews/get": () => ok({ ...review, response_text: "Thank you for staying." }) });
  const view = mountPublic();
  const reply = await screen.findByLabelText("Your reply");
  expect(reply).toHaveAttribute("maxLength", "2000");
  await userEvent.click(screen.getByRole("button", { name: "Publish reply" }));
  expect(reply).toHaveAttribute("aria-invalid", "true");
  expect(reply).toHaveAccessibleDescription(/Write your reply before publishing/);
  await userEvent.type(reply, "Thank you!");
  await userEvent.click(screen.getByRole("button", { name: "Publish reply" }));
  expect(await screen.findByText("Thank you for staying.")).toBeInTheDocument();
  expect(screen.queryByLabelText("Your reply")).not.toBeInTheDocument();
  view.unmount(); signIn("host", "host-2"); mountPublic();
  await screen.findByText(review.review_text);
  expect(screen.queryByLabelText("Your reply")).not.toBeInTheDocument();
});

it("clears private draft state and ignores an old response when the account changes", async () => {
  let finish!: (response: Response) => void;
  server({ "/reviews/byProperty": () => paged([]), "/auth/login": () => ok({ token: "new", expires_in: 3600, user: { id: "guest-2", role: "guest" } }) });
  const original = fetch;
  vi.stubGlobal("fetch", vi.fn((path, init) => path === "/reviews/create" ? new Promise<Response>(resolve => { finish = resolve; }) : original(path, init)));
  function Switch() { const { login } = useAuth(); return <button onClick={() => login("next@example.test", "test", "guest")}>Switch account</button>; }
  mountTrip(stay, <Switch />);
  await userEvent.selectOptions(await screen.findByLabelText("Rating"), "5");
  await userEvent.type(screen.getByRole("textbox", { name: "Your review" }), "Private unfinished draft");
  await userEvent.dblClick(screen.getByRole("button", { name: "Publish review" }));
  expect(vi.mocked(fetch).mock.calls.filter(([path]) => path === "/reviews/create")).toHaveLength(1);
  await userEvent.click(screen.getByRole("button", { name: "Switch account" }));
  await waitFor(() => expect(screen.queryByRole("textbox", { name: "Your review" })).not.toBeInTheDocument());
  await act(async () => finish(new Response(JSON.stringify({ data: review }))));
  expect(screen.queryByText(review.review_text)).not.toBeInTheDocument();
  expect(screen.queryByText("Private unfinished draft")).not.toBeInTheDocument();
});

it("times out a stalled lookup and offers retry without showing an empty form", async () => {
  vi.stubGlobal("fetch", vi.fn((_path, init) => new Promise<Response>((_, reject) => {
    init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
  })));
  vi.useFakeTimers();
  await act(async () => { mountTrip(); });
  await act(async () => vi.advanceTimersByTimeAsync(15000));
  expect(screen.getByText("Checking this stay’s review is taking too long. Please try again.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
  expect(screen.queryByRole("textbox", { name: "Your review" })).not.toBeInTheDocument();
});

it("retains a host's failed reply and shows the persisted reply after successful retry", async () => {
  signIn("host");
  let attempts = 0;
  server({ "/properties/get": () => ok({ title: "Garden apartment", host_id: "host-1" }), "/reviews/byProperty": () => paged([review]), "/reviews/respond": body => ++attempts === 1 ? fail(503, "UNAVAILABLE", "Reply service unavailable") : ok({ ...review, response_text: body.response_text }) });
  mountPublic();
  await userEvent.type(await screen.findByLabelText("Your reply"), "We hope to welcome you back.");
  await userEvent.click(screen.getByRole("button", { name: "Publish reply" }));
  expect(await screen.findByText("Reply service unavailable")).toBeInTheDocument();
  expect(screen.getByLabelText("Your reply")).toHaveValue("We hope to welcome you back.");
  await userEvent.click(screen.getByRole("button", { name: "Publish reply" }));
  expect(await screen.findByText("We hope to welcome you back.")).toBeInTheDocument();
  expect(screen.queryByLabelText("Your reply")).not.toBeInTheDocument();
});

it("requires a successful ownership lookup before showing host reply controls", async () => {
  signIn("host");
  server({ "/properties/get": () => fail(503, "UNAVAILABLE", "Unavailable"), "/reviews/byProperty": () => paged([review]) });
  mountPublic();
  expect(await screen.findByText(review.review_text)).toBeInTheDocument();
  expect(await screen.findByText("Couldn’t verify reply access")).toBeInTheDocument();
  expect(screen.queryByLabelText("Your reply")).not.toBeInTheDocument();
});

it("opens the completed trip's review panel from its History link and uses completed-stay copy", async () => {
  server({ "/bookings/get": () => ok(stay), "/reviews/byProperty": () => paged([]) });
  render(<AuthProvider><MemoryRouter initialEntries={["/trips/stay-1#review"]}><Routes><Route path="/trips/:reservationId" element={<BookingStatusPage />} /></Routes></MemoryRouter></AuthProvider>);
  expect(await screen.findByRole("heading", { name: "Your stay is complete" })).toBeInTheDocument();
  expect(await screen.findByRole("textbox", { name: "Your review" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Your review" })).toHaveFocus();
  expect(screen.queryByText(/You’re all set for your trip/)).not.toBeInTheDocument();
});
