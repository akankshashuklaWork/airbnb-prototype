import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useParams, useSearchParams } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { configureAxe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { fail, log, ok, server as apiServer } from "../test/helpers";
import { ToastProvider } from "../ui/Toast";
import { PropertyDetailPage } from "./PropertyDetailPage";

const review = { review_id: "review-1", reservation_id: "stay-1", property_id: "property-1", guest_id: "guest-1", host_id: "host-1", rating: 5, review_text: "A peaceful stay by the garden.", response_text: "Thank you for staying with us.", created_datetime: "2026-11-20T10:00:00Z", response_datetime: "2026-11-21T10:00:00Z" };
function server(routes: Parameters<typeof apiServer>[0]) {
  apiServer({ "/reviews/byProperty": () => ({ body: { data: [review], summary: { count: 1, average: 5 }, page: { page: 1, page_size: 5, total: 1 } } }), ...routes });
}

const property = {
  property_id: "property-1",
  host_id: "host-1",
  title: "Garden cabin",
  description: "A quiet place beside the trees.",
  property_type: "CABIN",
  city: "San Jose",
  state: "CA",
  country: "US",
  capacity: 4,
  bedrooms: 2,
  bathrooms: 1.5,
  nightly_price: 120,
  cleaning_fee: 30,
  rating: 4.8,
  review_count: 7,
  amenities: ["wifi", "kitchen"],
  images: Array.from({ length: 6 }, (_, index) => ({
    url: `https://images.example.test/photo-${index + 1}.jpg`,
    alt_text: `Garden cabin photo ${index + 1}`,
  })),
  status: "ACTIVE",
  instant_book: false,
};

const host = {
  host_id: "host-1",
  name: "Morgan Host",
  email: "private@example.test",
  phone: "+15551234567",
  profile_photo_url: null,
  verification_status: "VERIFIED",
  response_rate: 0.9,
  response_time: 60,
  host_since: "2020-05-10",
  access_level: "BASIC",
};

const available: { availability_version: number; is_available: boolean; conflicting_nights: string[] } = {
  availability_version: 3,
  is_available: true,
  conflicting_nights: [],
};

class TestSocket {
  static all: TestSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  sent: object[] = [];

  constructor(readonly url: string) {
    TestSocket.all.push(this);
  }

  send(data: string) {
    this.sent.push(JSON.parse(data));
  }

  close() {}

  open() {
    act(() => this.onopen?.());
  }

  push(frame: object) {
    act(() => this.onmessage?.({ data: JSON.stringify(frame) }));
  }
}

const axe = configureAxe({ rules: { region: { enabled: false } } });

function BookingDestination() {
  const { propertyId } = useParams();
  const [params] = useSearchParams();
  return (
    <section>
      <h1>Booking destination</h1>
      <output data-testid="booking-destination">{`${propertyId}?${params.toString()}`}</output>
    </section>
  );
}

function renderDetail(path = "/property/property-1") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route path="/property/:propertyId" element={<PropertyDetailPage />} />
            <Route path="/book/:propertyId" element={<BookingDestination />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}

function setSession(role: "guest" | "host" = "guest") {
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({
    token: "test-token",
    expiresAt: Date.now() + 3600000,
    user: { id: `${role}-1`, role },
  }));
}

beforeEach(() => {
  sessionStorage.clear();
  TestSocket.all = [];
  server({
    "/properties/get": () => ok(property),
    "/properties/availability": () => ok(available),
    "/properties/save": () => ok({ saved: true }),
    "/hosts/get": () => ok(host),
  });
});

afterEach(() => vi.unstubAllGlobals());

describe("property detail page", () => {
  it("renders the listing overview, available fields, and truthful review summary", async () => {
    renderDetail();

    expect(await screen.findByRole("heading", { name: "Garden cabin", level: 1 })).toBeInTheDocument();
    expect(screen.getByText("A quiet place beside the trees.")).toBeInTheDocument();
    expect(screen.getByText("2 bedrooms · 1.5 bathrooms · Up to 4 guests")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "What this place offers" })).toBeInTheDocument();
    expect(screen.getByText("Wifi")).toBeInTheDocument();
    expect(screen.getByText("Kitchen")).toBeInTheDocument();
    expect(await screen.findByText(review.review_text)).toBeInTheDocument();
    expect(screen.getByText(review.response_text)).toBeInTheDocument();
    expect(screen.getByText("5.00 out of 5 · 1 review")).toBeInTheDocument();
    expect(screen.getByText("Sign in to see host profile details.")).toBeInTheDocument();
    expect(log.calls.some((call) => call.path === "/reviews/byProperty" && call.body.property_id === property.property_id)).toBe(true);
    expect(log.calls.some((call) => call.path === "/hosts/get")).toBe(false);
  });

  it("pages persisted listing reviews and keeps booking usable when reviews fail", async () => {
    let failReviews = true;
    server({
      "/properties/get": () => ok(property),
      "/properties/availability": () => ok(available),
      "/reviews/byProperty": body => failReviews ? fail(503, "UNAVAILABLE", "Reviews are offline.") : { body: { data: [{ ...review, review_id: `review-${body.page}`, review_text: body.page === 1 ? "First review page" : "Second review page" }], summary: { count: 6, average: 5 }, page: { page: body.page, page_size: 5, total: 6 } } },
    });
    renderDetail("/property/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2");
    expect(await screen.findByText("Reviews are offline.")).toBeInTheDocument();
    const booking = screen.getByRole("complementary", { name: "Booking" });
    expect(await within(booking).findByText("These dates are available.")).toBeInTheDocument();
    expect(within(booking).getByRole("button", { name: "Request to book" })).toBeEnabled();
    failReviews = false;
    await userEvent.click(within(screen.getByRole("region", { name: "Reviews" })).getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("First review page")).toBeInTheDocument();
    await userEvent.click(within(screen.getByRole("navigation", { name: "Review pages" })).getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Second review page")).toBeInTheDocument();
    expect(screen.queryByText("First review page")).not.toBeInTheDocument();
  });

  it("loads public host fields only for a signed-in guest", async () => {
    setSession();
    renderDetail();

    expect(await screen.findByText("Morgan Host")).toBeInTheDocument();
    expect(screen.getByText("Hosting since May 2020")).toBeInTheDocument();
    expect(screen.getByText("Verified host")).toBeInTheDocument();
    expect(screen.queryByText("private@example.test")).not.toBeInTheDocument();
    expect(log.calls.some((call) => call.path === "/hosts/get" && call.body.host_id === "host-1")).toBe(true);
  });

  it("opens all photos, supports keyboard navigation, and restores focus on close", async () => {
    const user = userEvent.setup();
    renderDetail();

    const openButtons = await screen.findAllByRole("button", { name: "Open photo 1 of 6" });
    await user.click(openButtons[0]);
    const dialog = screen.getByRole("dialog", { name: "Photos of Garden cabin" });
    expect(within(dialog).getByRole("status")).toHaveTextContent("1 of 6");

    await user.keyboard("{ArrowRight}");
    expect(within(dialog).getByRole("status")).toHaveTextContent("2 of 6");
    await user.click(within(dialog).getByRole("button", { name: "Previous photo" }));
    expect(within(dialog).getByRole("status")).toHaveTextContent("1 of 6");
    await user.keyboard("{Escape}");

    expect(screen.queryByRole("dialog", { name: "Photos of Garden cabin" })).not.toBeInTheDocument();
    expect(openButtons[0]).toHaveFocus();
  });

  it("uses a generated accessible image when no gallery images exist", async () => {
    server({
      "/properties/get": () => ok({ ...property, images: [] }),
      "/properties/availability": () => ok(available),
      "/properties/save": () => ok({ saved: true }),
    });
    renderDetail();

    const images = await screen.findAllByRole("img", { name: "Illustration of Garden cabin" });
    expect(images).toHaveLength(2);
    // a cabin with no photos of its own gets a demo cabin photo (public/stays); other types fall back to the drawing
    images.forEach((image) => expect(image).toHaveAttribute("src", expect.stringMatching(/^\/stays\/cabin-\d\.jpg$|^data:image\/svg\+xml/)));
  });

  it("shows a not-found state for a missing property", async () => {
    server({
      "/properties/get": () => fail(404, "PROPERTY_NOT_FOUND", "No such property"),
      "/properties/availability": () => ok(available),
      "/properties/save": () => ok({ saved: true }),
    });
    renderDetail();

    expect(await screen.findByText("This stay could not be found")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Explore stays" })).toHaveAttribute("href", "/");
  });

  it("retries a property detail request after an API error", async () => {
    let attempts = 0;
    server({
      "/properties/get": () => ++attempts === 1 ? fail(503, "UNAVAILABLE", "Listings are unavailable.") : ok(property),
      "/properties/availability": () => ok(available),
      "/properties/save": () => ok({ saved: true }),
    });
    renderDetail();

    expect(await screen.findByText("Listings are unavailable.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "Garden cabin" })).toBeInTheDocument();
    await screen.findByText(review.review_text);
    expect(attempts).toBe(3); // The reviews section also checks property ownership.
  });

  it("does not allow requests for inactive listings", async () => {
    server({
      "/properties/get": () => ok({ ...property, status: "INACTIVE" }),
      "/properties/availability": () => ok(available),
      "/properties/save": () => ok({ saved: true }),
    });
    renderDetail();

    expect(await screen.findByText("This stay is unavailable")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Request to book" })).not.toBeInTheDocument();
    expect(log.calls.some((call) => call.path === "/properties/availability")).toBe(false);
  });

  it("checks date availability, estimates the full price, and carries the trip to booking", async () => {
    const user = userEvent.setup();
    renderDetail("/property/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2");

    const booking = await screen.findByRole("complementary", { name: "Booking" });
    expect(await within(booking).findByText("These dates are available.")).toBeInTheDocument();
    expect(within(booking).getByText("$120.00 × 3 nights")).toBeInTheDocument();
    expect(within(booking).getByText("$426.00")).toBeInTheDocument();
    expect(log.calls.some((call) =>
      call.path === "/properties/availability" &&
      call.body.action === "QUERY" &&
      call.body.start_date === "2099-06-01" &&
      call.body.end_date === "2099-06-04",
    )).toBe(true);

    await user.click(within(booking).getByRole("button", { name: "Request to book" }));
    expect(await screen.findByTestId("booking-destination")).toHaveTextContent(
      "property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2",
    );
  });

  it("disables booking and announces unavailable dates", async () => {
    server({
      "/properties/get": () => ok(property),
      "/properties/availability": () => ok({ ...available, is_available: false, conflicting_nights: ["2099-06-02"] }),
      "/properties/save": () => ok({ saved: true }),
    });
    renderDetail("/property/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2");

    expect(await screen.findByRole("alert")).toHaveTextContent("These dates are unavailable.");
    expect(screen.getByRole("button", { name: "Request to book" })).toBeDisabled();
  });

  it("retries an availability failure without reloading the property", async () => {
    let attempts = 0;
    server({
      "/properties/get": () => ok(property),
      "/properties/availability": () => ++attempts === 1 ? fail(503, "UNAVAILABLE", "Calendar is unavailable.") : ok(available),
      "/properties/save": () => ok({ saved: true }),
    });
    renderDetail("/property/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2");

    expect(await screen.findByText("Calendar is unavailable.")).toBeInTheDocument();
    const propertyReads = log.calls.filter((call) => call.path === "/properties/get").length;
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("These dates are available.")).toBeInTheDocument();
    expect(attempts).toBe(2);
    expect(log.calls.filter((call) => call.path === "/properties/get")).toHaveLength(propertyReads);
  });

  it("opens and closes the mobile booking sheet with focus restoration", async () => {
    const user = userEvent.setup();
    renderDetail();
    const trigger = await screen.findByRole("button", { name: "Choose dates" });
    await user.click(trigger);
    const dialog = screen.getByRole("dialog", { name: "Booking details" });
    expect(screen.getByRole("button", { name: "Close booking details" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Booking details" })).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
    expect(dialog).not.toBeInTheDocument();
  });

  it("recovers from invalid date parameters without sending an availability request", async () => {
    renderDetail("/property/property-1?check_in=2099-02-31&check_out=2099-03-03&guests=2");

    expect(await screen.findByRole("alert")).toHaveTextContent("Dates in this link are invalid or have passed.");
    expect(log.calls.some((call) => call.path === "/properties/availability")).toBe(false);
  });

  it("rejects guest counts above the listing capacity", async () => {
    renderDetail("/property/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=12");

    expect(await screen.findByRole("alert")).toHaveTextContent("This stay allows up to 4 guests.");
    expect(log.calls.some((call) => call.path === "/properties/availability")).toBe(false);
  });

  it("updates the availability check after an overlapping live reservation", async () => {
    setSession();
    let current = available;
    server({
      "/properties/get": () => ok(property),
      "/properties/availability": () => ok(current),
      "/properties/save": () => ok({ saved: true }),
      "/hosts/get": () => ok(host),
    });
    vi.stubGlobal("WebSocket", TestSocket);
    renderDetail("/property/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2");

    expect(await screen.findByText("These dates are available.")).toBeInTheDocument();
    await waitFor(() => expect(TestSocket.all.length).toBeGreaterThan(0));
    TestSocket.all.forEach(socket => socket.open());
    const socket = TestSocket.all.find(socket => socket.sent.some(frame => "action" in frame && frame.action === "subscribe"))!;
    expect(socket.sent).toContainEqual({ action: "subscribe", channel: "property:property-1" });
    current = { ...available, is_available: false, conflicting_nights: ["2099-06-02"] };
    socket.push({
      type: "availability.changed",
      channel: "property:property-1",
      data: { action: "RESERVE", start_date: "2099-06-02", end_date: "2099-06-03" },
    });

    expect(await screen.findByRole("alert")).toHaveTextContent("These dates are unavailable.");
  });

  it("does not call availability for a live event outside the selected stay", async () => {
    setSession();
    vi.stubGlobal("WebSocket", TestSocket);
    renderDetail("/property/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2");

    expect(await screen.findByText("These dates are available.")).toBeInTheDocument();
    await waitFor(() => expect(TestSocket.all.length).toBeGreaterThan(0));
    TestSocket.all.forEach(socket => socket.open());
    const socket = TestSocket.all.find(socket => socket.sent.some(frame => "action" in frame && frame.action === "subscribe"))!;
    const before = log.calls.filter((call) => call.path === "/properties/availability").length;
    socket.push({
      type: "availability.changed",
      channel: "property:property-1",
      data: { action: "RESERVE", start_date: "2099-06-04", end_date: "2099-06-06" },
    });
    await act(async () => {});
    expect(log.calls.filter((call) => call.path === "/properties/availability")).toHaveLength(before);
  });

  it("saves for guests and explains the guest-account requirement to visitors", async () => {
    const user = userEvent.setup();
    renderDetail();
    await user.click(await screen.findByRole("button", { name: "Save stay" }));
    expect(await screen.findByText("Log in to save stays")).toBeInTheDocument();
    expect(log.calls.some((call) => call.path === "/properties/save")).toBe(false);
  });
  it("has no accessibility violations on the page, with the lightbox open, or in the booking sheet", async () => {
    const user = userEvent.setup();
    const { container } = renderDetail("/property/property-1?check_in=2099-03-10&check_out=2099-03-13&guests=2");
    await screen.findByRole("heading", { name: "Garden cabin", level: 1 });
    await screen.findAllByText("These dates are available.");
    expect((await axe(container)).violations).toEqual([]);

    await user.click(screen.getAllByRole("button", { name: "Open photo 1 of 6" })[0]);
    const dialog = screen.getByRole("dialog", { name: "Photos of Garden cabin" });
    expect((await axe(dialog)).violations).toEqual([]);
    await user.keyboard("{Escape}");

    await user.click(screen.getByRole("button", { name: "Check availability" }));
    expect((await axe(screen.getByRole("dialog", { name: "Booking details" }))).violations).toEqual([]);
  });

  it("keeps the status, price breakdown and request button outside the scrolling part of the desktop card", async () => {
    renderDetail("/property/property-1?check_in=2099-03-10&check_out=2099-03-13&guests=2");
    const card = await screen.findByRole("complementary", { name: "Booking" });
    expect(await within(card).findByText("These dates are available.")).toBeInTheDocument();
    const scrolling = within(card).getByRole("heading", { name: "Dates" }).closest(".overflow-y-auto");
    expect(scrolling).not.toBeNull();
    expect(scrolling).toContainElement(within(card).getByRole("button", { name: "More guests" }));
    for (const fixed of [within(card).getByText("These dates are available."), within(card).getByRole("button", { name: "Request to book" })]) {
      expect(scrolling).not.toContainElement(fixed);
    }
  });

  it.each([
    [1, ["col-span-4 row-span-2"]],
    [2, ["col-span-2 row-span-2", "col-span-2 row-span-2"]],
    [3, ["col-span-2 row-span-2", "col-span-2 row-span-1", "col-span-2 row-span-1"]],
    [4, ["col-span-2 row-span-2", "col-span-2 row-span-1", "col-span-1 row-span-1", "col-span-1 row-span-1"]],
    [6, ["col-span-2 row-span-2", "col-span-1 row-span-1", "col-span-1 row-span-1", "col-span-1 row-span-1", "col-span-1 row-span-1"]],
  ])("lays the desktop gallery out so %i photo(s) fill the whole width", async (count, spans) => {
    server({
      "/properties/get": () => ok({ ...property, images: property.images.slice(0, count) }),
      "/properties/availability": () => ok(available),
    });
    renderDetail();
    await screen.findByRole("heading", { name: "Garden cabin", level: 1 });
    const gallery = screen.getByRole("region", { name: "Property photos" });
    const tiles = [...gallery.querySelectorAll<HTMLButtonElement>("button.overflow-hidden")];
    expect(tiles.map((tile) => spans.find((span) => tile.className.includes(span)) ?? "none")).toEqual(spans);
  });

  it("shows a stay the guest already saved as saved, finding it on a later page of the saved list", async () => {
    setSession();
    const others = Array.from({ length: 50 }, (_, index) => ({ property_id: `other-${index}` }));
    server({
      "/properties/get": () => ok(property),
      "/properties/availability": () => ok(available),
      "/hosts/get": () => ok(host),
      "/properties/saved": (body: { page: number }) => ({
        body: { data: body.page === 1 ? others : [{ property_id: "property-1" }], page: { page: body.page, page_size: 50, total: 51 }, trace_id: "trace-t" },
      }),
    });
    renderDetail();
    const heart = await screen.findByRole("button", { name: "Remove stay from saved" });
    expect(heart).toHaveAttribute("aria-pressed", "true");
    expect(log.calls.filter((call) => call.path === "/properties/saved").map((call) => call.body.page)).toEqual([1, 2]);
  });

  it("leaves the heart as Save when the stay is not in the saved list or the list cannot be read", async () => {
    setSession();
    server({
      "/properties/get": () => ok(property),
      "/properties/availability": () => ok(available),
      "/hosts/get": () => ok(host),
      "/properties/saved": () => ok([]),
    });
    const { unmount } = renderDetail();
    expect(await screen.findByRole("button", { name: "Save stay" })).toHaveAttribute("aria-pressed", "false");
    await waitFor(() => expect(log.calls.some((call) => call.path === "/properties/saved")).toBe(true));
    unmount();

    server({
      "/properties/get": () => ok(property),
      "/properties/availability": () => ok(available),
      "/hosts/get": () => ok(host),
      "/properties/saved": () => fail(500, "INTERNAL", "down"),
    });
    renderDetail();
    expect(await screen.findByRole("button", { name: "Save stay" })).toHaveAttribute("aria-pressed", "false");
  });
});

describe("listing view events", () => {
  const views = () => log.calls.filter((call) => call.path === "/events/ingest");

  it("records one property.viewed event with the listing's analytics fields", async () => {
    renderDetail();
    await screen.findByRole("heading", { name: "Garden cabin", level: 1 });
    await waitFor(() => expect(views()).toHaveLength(1));
    const [view] = views();
    expect(view.body).toMatchObject({
      event_type: "property.viewed",
      payload: { property_id: "property-1", host_id: "host-1", city: "San Jose", property_type: "CABIN", source: "detail" },
    });
    expect(view.body.session_id).toMatch(/^[A-Za-z0-9_-]{1,64}$/);
  });

  it("keeps one session id across views and does not count the host viewing their own listing", async () => {
    setSession("guest");
    const first = renderDetail();
    await waitFor(() => expect(views()).toHaveLength(1));
    first.unmount();
    renderDetail();
    await waitFor(() => expect(views()).toHaveLength(2));
    expect(views()[0].body.session_id).toBe(views()[1].body.session_id);

    cleanupViews();
    setSession("host");
    renderDetail();
    await screen.findByRole("heading", { name: "Garden cabin", level: 1 });
    expect(views()).toHaveLength(0);
  });

  it("keeps the page working when the analytics service is down", async () => {
    server({
      "/properties/get": () => ok(property),
      "/properties/availability": () => ok(available),
      "/events/ingest": () => fail(503, "UNAVAILABLE", "Analytics is offline."),
    });
    renderDetail();
    expect(await screen.findByRole("heading", { name: "Garden cabin", level: 1 })).toBeInTheDocument();
    await waitFor(() => expect(views()).toHaveLength(1));
    expect(screen.queryByText("Analytics is offline.")).not.toBeInTheDocument();
  });

  function cleanupViews() {
    log.calls = log.calls.filter((call) => call.path !== "/events/ingest");
  }
});
