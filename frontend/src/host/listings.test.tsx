import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, it } from "vitest";
import { axe } from "vitest-axe";
import { AuthProvider } from "../auth/AuthContext";
import { fail, log, ok, server } from "../test/helpers";
import { ToastProvider } from "../ui";
import { HostConsole } from "./HostConsole";
import { validate } from "./ListingEditor";

const listing = { property_id: "prop-1", title: "Garden studio", city: "San Jose", state: "CA", nightly_price: 125, capacity: 2, status: "ACTIVE" };
const details = {
  ...listing, description: "A quiet studio.", property_type: "APARTMENT", address_line: "1 Main St", postal_code: null,
  latitude: null, longitude: null, bedrooms: 1, bathrooms: 1, cleaning_fee: 20, amenities: ["wifi"], instant_book: false,
  images: [], row_version: 4,
};
const routes = () => ({
  "/properties/search": () => ok([listing]),
  "/properties/get": () => ok(details),
  "/bookings/byProperty": () => ok([]),
  "/properties/availability": () => ok({ availability_version: 1, blocked: [], reserved: [] }),
});
const mount = () => render(<AuthProvider><ToastProvider><MemoryRouter initialEntries={["/host"]}><HostConsole /></MemoryRouter></ToastProvider></AuthProvider>);
const calls = (path: string) => log.calls.filter(call => call.path === path);
const type = async (label: string | RegExp, value: string) => {
  const input = screen.getByLabelText(label);
  await userEvent.clear(input);
  if (value) await userEvent.type(input, value);
};
const openDetails = async () => {
  await userEvent.click(await screen.findByRole("button", { name: "Manage listing: Garden studio" }));
  await userEvent.click(screen.getByRole("button", { name: "Details" }));
  await screen.findByRole("heading", { name: "Listing details" });
};

beforeEach(() => {
  sessionStorage.clear();
  sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 60000, user: { id: "host-1", role: "host" } }));
});

it("creates a listing with exactly the entered fields and returns to a refreshed list", async () => {
  server({ ...routes(), "/properties/create": body => ok({ ...details, ...body, property_id: "prop-2", row_version: 1 }) });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Add a listing" }));
  await type("Title *", "Lake cabin");
  await type("Description *", "Cabin by the water.");
  await userEvent.selectOptions(screen.getByLabelText("Property type"), "CABIN");
  await type("Street address *", "9 Shore Rd");
  await type("City *", "Tahoe City");
  await type("State *", "CA");
  await type("Guests *", "4");
  await type("Bathrooms *", "1.5");
  await type("Nightly price (USD) *", "19.99");
  await type("Cleaning fee (USD) *", "35");
  await userEvent.click(screen.getByLabelText("Wifi"));
  await userEvent.click(screen.getByLabelText("Fireplace"));
  await userEvent.click(screen.getByLabelText(/Instant book/));
  await userEvent.click(screen.getByRole("button", { name: "Add a photo" }));
  await type("Photo 1 link", "https://img.example/cabin.jpg");
  await type("Photo 1 description", "Cabin front");
  await userEvent.click(screen.getByRole("button", { name: "Create listing" }));
  await waitFor(() => expect(calls("/properties/create")).toHaveLength(1));
  expect(calls("/properties/create")[0].body).toEqual({
    title: "Lake cabin", description: "Cabin by the water.", property_type: "CABIN", address_line: "9 Shore Rd",
    city: "Tahoe City", state: "CA", capacity: 4, bedrooms: 1, bathrooms: 1.5, nightly_price: 19.99, cleaning_fee: 35,
    amenities: ["wifi", "fireplace"], instant_book: true, images: [{ url: "https://img.example/cabin.jpg", alt_text: "Cabin front" }],
    status: "ACTIVE",
  });
  expect(await screen.findByRole("heading", { name: "Your listings" })).toBeInTheDocument();
  await waitFor(() => expect(calls("/properties/search").length).toBeGreaterThanOrEqual(2));
  expect(await screen.findByText("Listing created")).toBeInTheDocument();
}, 15000);

it("blocks an incomplete form and sends nothing", async () => {
  server(routes());
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Add a listing" }));
  expect(screen.getByLabelText("Title *")).toHaveFocus();
  await userEvent.click(screen.getByRole("button", { name: "Create listing" }));
  expect(screen.getAllByText("This field is required.").length).toBe(5);
  expect(screen.getByText("Enter a number.")).toBeInTheDocument();
  expect(calls("/properties/create")).toHaveLength(0);
  expect(screen.getByLabelText("Title *")).toHaveFocus();
  expect(screen.getByRole("heading", { level: 1, name: "New listing" })).toBeInTheDocument();
});

it("focuses the first invalid field in the displayed form order", async () => {
  server(routes());
  mount();
  await openDetails();
  await type("Latitude", "91");
  await type("Longitude", "0");
  await type("Nightly price (USD) *", "0");
  await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(screen.getByLabelText("Latitude")).toHaveFocus();
  expect(calls("/properties/update")).toHaveLength(0);
});

it("keeps coordinates in a closed optional section that opens when they need fixing", async () => {
  server(routes());
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Add a listing" }));
  const section = screen.getByText("Exact map position (optional)").closest("details")!;
  expect(section).not.toHaveAttribute("open");
  await userEvent.click(screen.getByText("Exact map position (optional)"));
  await type("Latitude", "37.3");
  await userEvent.click(screen.getByText("Exact map position (optional)"));
  expect(section).not.toHaveAttribute("open");
  await userEvent.click(screen.getByRole("button", { name: "Create listing" }));
  expect(section).toHaveAttribute("open");
  expect(screen.getByText("Enter both latitude and longitude, or neither.")).toBeInTheDocument();
});

it("validates numbers by their written form so prices like 19.99 pass", () => {
  const base = {
    title: "T", description: "D", property_type: "HOUSE", address_line: "A", city: "C", state: "S", postal_code: "",
    latitude: "", longitude: "", capacity: "2", bedrooms: "1", bathrooms: "1", nightly_price: "19.99", cleaning_fee: "0",
    amenities: [], instant_book: false, images: [], status: "ACTIVE",
  };
  expect(validate(base)).toEqual({});
  expect(validate({ ...base, nightly_price: "19.999" }).nightly_price).toBe("Enter a number with at most 2 decimal places.");
  expect(validate({ ...base, nightly_price: "0.5" }).nightly_price).toBe("Enter a value from 1 to 10000.");
  expect(validate({ ...base, capacity: "2.5" }).capacity).toBe("Enter a whole number.");
  expect(validate({ ...base, capacity: "17" }).capacity).toBe("Enter a value from 1 to 16.");
  expect(validate({ ...base, bathrooms: "1.3" }).bathrooms).toBe("Use whole or half numbers, for example 1.5.");
  expect(validate({ ...base, latitude: "37.3" }).longitude).toBe("Enter both latitude and longitude, or neither.");
  expect(validate({ ...base, latitude: "37.123456", longitude: "-121.9" })).toEqual({});
  expect(validate({ ...base, latitude: "95", longitude: "0" }).latitude).toBe("Enter a value from -90 to 90.");
  expect(validate({ ...base, images: [{ url: "x", alt_text: " " }] }).images).toBe("Every photo needs a link and a description.");
});

it("edits only the changed fields with the version it read and shows the new title", async () => {
  server({ ...routes(), "/properties/update": body => ok({ ...details, ...body, row_version: 5 }) });
  mount();
  await openDetails();
  expect(calls("/properties/get")[0].body).toEqual({ property_id: "prop-1" });
  await type("Title *", "Garden suite");
  await type("Nightly price (USD) *", "140");
  await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
  await waitFor(() => expect(calls("/properties/update")).toHaveLength(1));
  expect(calls("/properties/update")[0].body).toEqual({ property_id: "prop-1", expected_row_version: 4, title: "Garden suite", nightly_price: 140 });
  expect(await screen.findByRole("heading", { level: 1, name: "Garden suite" })).toBeInTheDocument();
});

it("sends nothing when nothing changed", async () => {
  server(routes());
  mount();
  await openDetails();
  await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
  await waitFor(() => expect(screen.queryByRole("heading", { name: "Listing details" })).not.toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Reservations" })).toHaveAttribute("aria-current", "page");
  expect(calls("/properties/update")).toHaveLength(0);
});

it("explains a version conflict and reloads the latest listing", async () => {
  server({ ...routes(), "/properties/update": () => fail(409, "STALE_VERSION", "The listing was changed by someone else; reload and retry") });
  mount();
  await openDetails();
  await type("Title *", "Garden suite");
  await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByText(/changed somewhere else/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Reload listing" }));
  await waitFor(() => expect(calls("/properties/get")).toHaveLength(2));
  expect(await screen.findByDisplayValue("Garden studio")).toBeInTheDocument();
});

it("shows a server validation error without leaving the form", async () => {
  server({ ...routes(), "/properties/create": () => fail(422, "VALIDATION_ERROR", "city: too long") });
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Add a listing" }));
  for (const [label, value] of [["Title *", "T"], ["Description *", "D"], ["Street address *", "A"], ["City *", "C"], ["State *", "S"], ["Nightly price (USD) *", "90"]]) await type(label, value);
  await userEvent.click(screen.getByRole("button", { name: "Create listing" }));
  expect(await screen.findByText("city: too long")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "New listing" })).toBeInTheDocument();
});

it("deletes only after confirmation and returns to a refreshed list", async () => {
  server({ ...routes(), "/properties/delete": body => ok({ property_id: body.property_id, status: "DELETED" }) });
  mount();
  await openDetails();
  await userEvent.click(screen.getByRole("button", { name: "Delete listing" }));
  expect(calls("/properties/delete")).toHaveLength(0);
  expect(screen.getByRole("button", { name: "Keep listing" })).toHaveFocus();
  await userEvent.click(screen.getByRole("button", { name: "Keep listing" }));
  expect(screen.getByRole("button", { name: "Delete listing" })).toHaveFocus();
  await userEvent.click(screen.getByRole("button", { name: "Delete listing" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, delete this listing" }));
  await waitFor(() => expect(calls("/properties/delete")).toEqual([{ path: "/properties/delete", body: { property_id: "prop-1" } }]));
  expect(await screen.findByRole("heading", { name: "Your listings" })).toBeInTheDocument();
  await waitFor(() => expect(calls("/properties/search").length).toBeGreaterThanOrEqual(2));
});

it("filters owned listings by city and type and can clear them", async () => {
  server(routes());
  mount();
  await screen.findByText("Garden studio");
  await type("City", "San Jose");
  await userEvent.click(screen.getByRole("button", { name: "Apply filters" }));
  await waitFor(() => expect(calls("/properties/search").at(-1)?.body).toEqual({ host_id: "host-1", city: "San Jose", page: 1, page_size: 6 }));
  await userEvent.selectOptions(screen.getByLabelText("Property type"), "LOFT");
  await waitFor(() => expect(calls("/properties/search").at(-1)?.body).toEqual({ host_id: "host-1", city: "San Jose", property_type: "LOFT", page: 1, page_size: 6 }));
  await userEvent.click(screen.getByRole("button", { name: "Clear filters" }));
  await waitFor(() => expect(calls("/properties/search").at(-1)?.body).toEqual({ host_id: "host-1", page: 1, page_size: 6 }));
});

it("marks hidden listings so the host knows guests cannot see them", async () => {
  server({ ...routes(), "/properties/search": () => ok([{ ...listing, status: "DRAFT" }]) });
  mount();
  const card = (await screen.findByText("Garden studio")).closest("article") as HTMLElement;
  expect(within(card).getByText("Draft, hidden from guests")).toBeInTheDocument();
});

it("has no accessibility violations on the editor", async () => {
  server(routes());
  const { container } = mount();
  await userEvent.click(await screen.findByRole("button", { name: "Add a listing" }));
  expect((await axe(container)).violations).toEqual([]);
});


it("focuses the missing photo link or description without saving", async () => {
  server(routes());
  mount();
  await openDetails();
  await userEvent.click(screen.getByRole("button", { name: "Add a photo" }));
  await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(screen.getByLabelText("Photo 1 link")).toHaveFocus();
  expect(screen.getByLabelText("Photo 1 link")).toHaveAttribute("aria-invalid", "true");
  await type("Photo 1 link", "https://example.test/photo.jpg");
  await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(screen.getByLabelText("Photo 1 description")).toHaveFocus();
  expect(screen.getByLabelText("Photo 1 description")).toHaveAttribute("aria-invalid", "true");
  expect(calls("/properties/update")).toHaveLength(0);
});

it("adds a demo photo from the picker with a link and description, ready to edit", async () => {
  server(routes());
  mount();
  await userEvent.click(await screen.findByRole("button", { name: "Add a listing" }));
  await userEvent.click(screen.getByRole("button", { name: "Choose a demo photo" }));
  await userEvent.click(screen.getByRole("button", { name: /Add demo photo: Lakeside log cabin/ }));
  expect(screen.getByLabelText("Photo 1 link")).toHaveValue("/stays/cabin-2.jpg");
  expect(screen.getByLabelText("Photo 1 description")).toHaveValue("Lakeside log cabin with a wooden deck");
  expect(screen.queryByRole("group", { name: "Demo photos" })).not.toBeInTheDocument();
});
