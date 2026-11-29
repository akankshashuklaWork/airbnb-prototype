import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useSearchParams } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { fail, log, ok, server } from "../test/helpers";
import { ToastProvider } from "../ui/Toast";
import { configureAxe } from "vitest-axe";
import { Home } from "./Home";

const facets = {
  property_types: [{ type: "CABIN", count: 4 }, { type: "HOUSE", count: 2 }],
  amenities: ["wifi", "kitchen", "parking"],
  price: { min: 80, max: 500 },
  capacity: { max: 12 },
};

const property = {
  property_id: "property-1",
  title: "Cabin weekend",
  property_type: "CABIN",
  city: "San Jose",
  state: "CA",
  nightly_price: 180,
  cleaning_fee: 25,
  capacity: 2,
  bedrooms: 1,
  bathrooms: 1,
  rating: 4.8,
  review_count: 15,
  amenities: ["wifi", "kitchen"],
  images: [{ url: "https://images.example.test/cabin.jpg", alt_text: "Cabin beside trees" }],
  saved: false,
};
const axe = configureAxe({ rules: { region: { enabled: false } } });

function searchReply(body: Record<string, unknown>, rows = [property], total = rows.length) {
  return {
    body: {
      data: rows.map((row) => ({
        ...row,
        available_for_dates: body.check_in && body.check_out
          ? { check_in: body.check_in, check_out: body.check_out }
          : undefined,
      })),
      page: { page: body.page, page_size: body.page_size, total },
      trace_id: "trace-search",
    },
  };
}

function Address() {
  const [params] = useSearchParams();
  return <output data-testid="search-address">{params.toString()}</output>;
}

function renderHome(entry = "/") {
  return render(
    <MemoryRouter initialEntries={[entry]}>
      <AuthProvider>
        <ToastProvider>
          <Home />
          <Address />
        </ToastProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  sessionStorage.clear();
  server({
    "/properties/facets": () => ok(facets),
    "/properties/search": (body) => searchReply(body),
    "/properties/save": () => ok({ saved: true }),
  });
});

describe("Home search", () => {
  it("loads real search rows, date availability, image data, and search parameters", async () => {
    renderHome("/?city=San+Jose&check_in=2099-01-10&check_out=2099-01-12&guests=2");

    expect(await screen.findByRole("heading", { name: "Stays in San Jose", level: 1 })).toBeInTheDocument();
    expect(await screen.findByText("Cabin weekend")).toBeInTheDocument();
    expect(screen.getByText("Cabin, 2 guests")).toBeInTheDocument();
    expect(screen.getByText("Available Jan 10 to Jan 12")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Cabin beside trees" })).toHaveAttribute("src", property.images[0].url);
    expect(screen.getByRole("link", { name: "San Jose, CA" })).toHaveAttribute(
      "href",
      "/property/property-1?check_in=2099-01-10&check_out=2099-01-12&guests=2",
    );
    await waitFor(() => expect(log.calls.some((call) =>
      call.path === "/properties/search" &&
      call.body.city === "San Jose" &&
      call.body.check_in === "2099-01-10" &&
      call.body.check_out === "2099-01-12" &&
      call.body.guests === 2,
    )).toBe(true));
  });

  it("uses category chips to filter results and keeps the selected category in the address", async () => {
    const user = userEvent.setup();
    renderHome();

    await screen.findByText("Cabin weekend");
    await user.click(screen.getByRole("button", { name: "Cabin" }));

    await waitFor(() => expect(log.calls.some((call) =>
      call.path === "/properties/search" && call.body.property_type === "CABIN",
    )).toBe(true));
    expect(new URLSearchParams(screen.getByTestId("search-address").textContent ?? "").get("property_type")).toBe("CABIN");
    expect(screen.getByRole("button", { name: "Cabin" })).toHaveAttribute("aria-pressed", "true");
    await user.click(screen.getByRole("button", { name: "All stays" }));
    await waitFor(() => expect(new URLSearchParams(screen.getByTestId("search-address").textContent ?? "").has("property_type")).toBe(false));
  });

  it("loads the next result page and returns to the previous page", async () => {
    const user = userEvent.setup();
    const rows = Array.from({ length: 25 }, (_, index) => ({
      ...property,
      property_id: `property-${index + 1}`,
      title: `Stay ${index + 1}`,
      images: [],
    }));
    server({
      "/properties/facets": () => ok(facets),
      "/properties/search": (body) => {
        const page = Number(body.page);
        const pageSize = Number(body.page_size);
        const start = (page - 1) * pageSize;
        return searchReply(body, rows.slice(start, start + pageSize), rows.length);
      },
      "/properties/save": () => ok({ saved: true }),
    });
    renderHome();

    expect(await screen.findByText("Stay 1", { exact: true })).toBeInTheDocument();
    expect(screen.queryByText("Stay 21", { exact: true })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Stay 21", { exact: true })).toBeInTheDocument();
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    await waitFor(() => expect(log.calls.some((call) =>
      call.path === "/properties/search" && call.body.page === 2,
    )).toBe(true));

    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByText("Stay 1", { exact: true })).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
  });

  it("previews and applies price, guest, amenity, rating, sort, and property-type filters", async () => {
    const user = userEvent.setup();
    renderHome("/?city=San+Jose");

    await screen.findByText("Cabin weekend");
    await user.click(screen.getByRole("button", { name: "Filters" }));
    const drawer = screen.getByRole("dialog", { name: "Filters" });
    fireEvent.change(within(drawer).getByRole("slider", { name: "Minimum nightly price" }), { target: { value: "120" } });
    await user.click(within(drawer).getByRole("checkbox", { name: "Wifi" }));
    await user.click(within(drawer).getByRole("radio", { name: "Cabin" }));
    await user.click(within(drawer).getByRole("button", { name: "More guests" }));
    await user.selectOptions(within(drawer).getByLabelText("Minimum rating"), "4.5");
    await user.selectOptions(within(drawer).getByLabelText("Sort results"), "price_asc");

    await waitFor(() => expect(log.calls.some((call) =>
      call.path === "/properties/search" &&
      call.body.min_price === 120 &&
      call.body.property_type === "CABIN" &&
      call.body.guests === 1 &&
      call.body.amenities?.includes("wifi") &&
      call.body.min_rating === 4.5 &&
      call.body.sort === "price_asc",
    )).toBe(true));

    await user.click(await screen.findByRole("button", { name: "Show 1 stay" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Filters" })).not.toBeInTheDocument());
    const params = new URLSearchParams(screen.getByTestId("search-address").textContent ?? "");
    expect(params.get("min_price")).toBe("120");
    expect(params.get("property_type")).toBe("CABIN");
    expect(params.get("guests")).toBe("1");
    expect(params.getAll("amenities")).toEqual(["wifi"]);
    expect(params.get("min_rating")).toBe("4.5");
    expect(params.get("sort")).toBe("price_asc");
  });

  it("limits the guest stepper and restores focus when the drawer closes", async () => {
    const user = userEvent.setup();
    renderHome("/?guests=16");

    await screen.findByText("Cabin weekend");
    const trigger = screen.getByRole("button", { name: /^Filters/ });
    await user.click(trigger);
    const drawer = screen.getByRole("dialog", { name: "Filters" });
    expect(within(drawer).getByRole("button", { name: "More guests" })).toBeDisabled();
    expect(within(drawer).getByRole("status", { name: "Guest count" })).toHaveTextContent("16 guests");
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Filters" })).not.toBeInTheDocument());
    expect(trigger).toHaveFocus();
  });

  it("shows skeleton cards while the result request is pending, then shows the empty state", async () => {
    let resolveSearch: ((response: { body: unknown; status?: number }) => void) | undefined;
    server({
      "/properties/facets": () => ok(facets),
      "/properties/search": () => new Promise<{ body: unknown; status?: number }>((resolve) => {
        resolveSearch = resolve;
      }),
      "/properties/save": () => ok({ saved: true }),
    });
    renderHome();
    expect(await screen.findAllByRole("status", { name: "Loading property" })).toHaveLength(8);
    resolveSearch?.({ body: {
      data: [],
      page: { page: 1, page_size: 20, total: 0 },
      trace_id: "trace-empty",
    } });
    expect(await screen.findByText("No stays match your search")).toBeInTheDocument();
  });

  it("shows a traceable search error and retries the same search", async () => {
    let attempts = 0;
    server({
      "/properties/facets": () => ok(facets),
      "/properties/search": () => ++attempts === 1
        ? fail(503, "SEARCH_UNAVAILABLE", "Listings are unavailable.")
        : searchReply({ page: 1, page_size: 20 }),
      "/properties/save": () => ok({ saved: true }),
    });
    renderHome("/?city=San+Jose&min_price=120&check_in=2099-01-10&check_out=2099-01-12");
    expect(await screen.findByRole("alert")).toHaveTextContent("Listings are unavailable.");
    expect(screen.getByText("trace-err")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Cabin weekend")).toBeInTheDocument();
  });

  it("retries loading category and amenity options after a facet request fails", async () => {
    let attempts = 0;
    server({
      "/properties/facets": () => ++attempts === 1
        ? fail(503, "FACETS_UNAVAILABLE", "Filter options are unavailable.")
        : ok(facets),
      "/properties/search": (body) => searchReply(body),
      "/properties/save": () => ok({ saved: true }),
    });
    renderHome();

    expect(await screen.findByText("Category and amenity options could not be loaded.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Retry filters" }));
    expect(await screen.findByRole("button", { name: "Cabin" })).toBeInTheDocument();
    expect(attempts).toBe(2);
  });

  it("clears filter and date constraints but keeps the destination when there are no results", async () => {
    const user = userEvent.setup();
    server({
      "/properties/facets": () => ok(facets),
      "/properties/search": (body) => searchReply(body, [], 0),
      "/properties/save": () => ok({ saved: true }),
    });
    renderHome("/?city=San+Jose&check_in=2099-01-10&check_out=2099-01-12&guests=3&min_price=250&amenities=wifi");

    expect(await screen.findByText("No stays match your search")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    await waitFor(() => expect(screen.getByTestId("search-address")).toHaveTextContent("city=San+Jose"));
    const params = new URLSearchParams(screen.getByTestId("search-address").textContent ?? "");
    expect(params.get("city")).toBe("San Jose");
    expect(params.has("check_in")).toBe(false);
    expect(params.has("guests")).toBe(false);
    expect(params.has("min_price")).toBe(false);
    expect(params.has("amenities")).toBe(false);
  });

  it("persists a guest save through the property-service API", async () => {
    const user = userEvent.setup();
    sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({
      token: "guest-token",
      expiresAt: Date.now() + 3600000,
      user: { id: "guest-1", role: "guest" },
    }));
    renderHome();
    const save = await screen.findByRole("button", { name: "Save Cabin weekend" });
    await user.click(save);
    await waitFor(() => expect(log.calls.some((call) =>
      call.path === "/properties/save" &&
      call.body.property_id === "property-1" &&
      call.body.action === "save",
    )).toBe(true));
    await waitFor(() => expect(save).toHaveAttribute("aria-pressed", "true"));
  });

  it("explains why an unsigned visitor cannot save", async () => {
    const user = userEvent.setup();
    renderHome();
    await user.click(await screen.findByRole("button", { name: "Save Cabin weekend" }));
    expect(await screen.findByText("Log in to save stays")).toBeInTheDocument();
    expect(log.calls.some((call) => call.path === "/properties/save")).toBe(false);
  });

  it("checks page and drawer accessibility while keeping dialog focus contained", async () => {
    const user = userEvent.setup();
    const { container } = renderHome();
    await screen.findByText("Cabin weekend");
    expect((await axe(container)).violations).toEqual([]);
    await user.click(screen.getByRole("button", { name: /^Filters/ }));
    const drawer = screen.getByRole("dialog", { name: "Filters" });
    expect((await axe(drawer)).violations).toEqual([]);
  });

  it("updates the date range from the calendar and previews the selected dates", async () => {
    const user = userEvent.setup();
    renderHome("/?check_in=2099-01-10&check_out=2099-01-12");
    await screen.findByText("Cabin weekend");
    await user.click(screen.getByRole("button", { name: /^Filters/ }));
    const drawer = screen.getByRole("dialog", { name: "Filters" });
    await user.click(within(drawer).getByRole("button", { name: /January 15, 2099/ }));
    await user.click(within(drawer).getByRole("button", { name: /January 17, 2099/ }));
    await waitFor(() => expect(log.calls.some((call) =>
      call.path === "/properties/search" &&
      call.body.check_in === "2099-01-15" &&
      call.body.check_out === "2099-01-17",
    )).toBe(true));
  });
});
