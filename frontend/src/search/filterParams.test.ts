import { describe, expect, it } from "vitest";
import { EMPTY } from "./params";
import {
  DEFAULT_FILTERS,
  SEARCH_PAGE_SIZE,
  buildSearchRequest,
  preserveFilterParams,
  readFilters,
  readPage,
  validateSearchFilters,
  writeSearchParams,
} from "./filterParams";

describe("search filter parameters", () => {
  it("reads valid filters and rejects malformed, out-of-range, and inverted values", () => {
    const valid = readFilters(new URLSearchParams(
      "min_price=100&max_price=450&property_type=CABIN&amenities=wifi&amenities=kitchen&min_rating=4.5&sort=price_asc",
    ));
    expect(valid).toEqual({
      filters: {
        minPrice: 100,
        maxPrice: 450,
        propertyType: "CABIN",
        amenities: ["wifi", "kitchen"],
        minRating: 4.5,
        sort: "price_asc",
      },
      error: null,
    });
    expect(readFilters(new URLSearchParams("min_price=10001")).error).not.toBeNull();
    expect(readFilters(new URLSearchParams("min_price=bad")).error).not.toBeNull();
    expect(readFilters(new URLSearchParams("min_price=500&max_price=100")).error).not.toBeNull();
    expect(readFilters(new URLSearchParams("sort=unknown")).error).not.toBeNull();
  });

  it("builds the property-service request with only selected filters and server-compatible names", () => {
    const search = { city: " San Jose ", checkIn: "2099-01-10", checkOut: "2099-01-12", guests: 2 };
    const filters = {
      ...DEFAULT_FILTERS,
      minPrice: 100,
      maxPrice: 450,
      propertyType: "CABIN",
      amenities: ["wifi", "kitchen"],
      minRating: 4.5,
      sort: "price_asc" as const,
    };
    expect(buildSearchRequest(search, filters, 2)).toEqual({
      city: "San Jose",
      check_in: "2099-01-10",
      check_out: "2099-01-12",
      min_price: 100,
      max_price: 450,
      property_type: "CABIN",
      guests: 2,
      amenities: ["kitchen", "wifi"],
      min_rating: 4.5,
      sort: "price_asc",
      page: 2,
      page_size: SEARCH_PAGE_SIZE,
    });
    expect(buildSearchRequest(EMPTY, DEFAULT_FILTERS)).toEqual({
      sort: "rating_desc",
      page: 1,
      page_size: SEARCH_PAGE_SIZE,
    });
  });

  it("writes a shareable query, keeps repeated amenities, and resets invalid pages", () => {
    const params = writeSearchParams(
      { city: "San Jose", checkIn: "", checkOut: "", guests: 0 },
      { ...DEFAULT_FILTERS, propertyType: "CABIN", amenities: ["wifi", "kitchen"], minPrice: 120 },
      3,
    );
    expect(params.get("city")).toBe("San Jose");
    expect(params.get("property_type")).toBe("CABIN");
    expect(params.getAll("amenities")).toEqual(["kitchen", "wifi"]);
    expect(params.get("min_price")).toBe("120");
    expect(readPage(new URLSearchParams("page=3"))).toBe(3);
    expect(readPage(new URLSearchParams("page=0"))).toBe(1);
    expect(readPage(new URLSearchParams("page=1001"))).toBe(1);
  });

  it("keeps active filters when the header changes the destination", () => {
    const next = preserveFilterParams(
      new URLSearchParams("city=Rome"),
      new URLSearchParams("min_price=120&amenities=wifi&amenities=kitchen&sort=price_asc&page=4"),
    );
    expect(next.toString()).toBe("city=Rome&min_price=120&amenities=wifi&amenities=kitchen&sort=price_asc");
  });

  it("rejects impossible dates and values not present in the service facets", () => {
    expect(validateSearchFilters(
      { ...EMPTY, checkIn: "2099-02-30", checkOut: "2099-03-02" },
      DEFAULT_FILTERS,
    )).toMatch(/valid calendar dates/);
    expect(validateSearchFilters(
      EMPTY,
      { ...DEFAULT_FILTERS, propertyType: "UNKNOWN" },
      ["CABIN"],
      ["wifi"],
    )).toMatch(/property type/);
    expect(validateSearchFilters(
      EMPTY,
      { ...DEFAULT_FILTERS, amenities: ["unknown"] },
      ["CABIN"],
      ["wifi"],
    )).toMatch(/amenities/);
  });
});
