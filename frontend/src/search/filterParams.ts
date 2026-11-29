import { toQuery, validate, type Search } from "./params";

export type SearchSort = "rating_desc" | "price_asc" | "price_desc";

export interface SearchFilters {
  minPrice: number | null;
  maxPrice: number | null;
  propertyType: string;
  amenities: string[];
  minRating: number | null;
  sort: SearchSort;
}

export interface SearchRequest {
  city?: string;
  check_in?: string;
  check_out?: string;
  min_price?: number;
  max_price?: number;
  property_type?: string;
  guests?: number;
  amenities?: string[];
  min_rating?: number;
  sort: SearchSort;
  page: number;
  page_size: number;
}

export const DEFAULT_FILTERS: SearchFilters = {
  minPrice: null,
  maxPrice: null,
  propertyType: "",
  amenities: [],
  minRating: null,
  sort: "rating_desc",
};

export const SEARCH_PAGE_SIZE = 20;

const FILTER_QUERY_KEYS = ["min_price", "max_price", "property_type", "amenities", "min_rating", "sort"] as const;
const SORT_VALUES: SearchSort[] = ["rating_desc", "price_asc", "price_desc"];

function isSearchSort(value: string): value is SearchSort {
  return SORT_VALUES.some((sort) => sort === value);
}

function isCalendarDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

function readDecimal(params: URLSearchParams, name: string, maximum: number): { value: number | null; error: boolean } {
  const raw = params.get(name);
  if (raw === null || raw === "") return { value: null, error: false };
  if (!/^\d+(?:\.\d{1,2})?$/.test(raw)) return { value: null, error: true };
  const value = Number(raw);
  return value >= 0 && value <= maximum ? { value, error: false } : { value: null, error: true };
}

export function readFilters(params: URLSearchParams): { filters: SearchFilters; error: string | null } {
  const minPrice = readDecimal(params, "min_price", 10000);
  const maxPrice = readDecimal(params, "max_price", 10000);
  const minRating = readDecimal(params, "min_rating", 5);
  const propertyType = params.get("property_type") ?? "";
  const amenities = [...new Set(params.getAll("amenities").filter(Boolean))];
  const sortValue = params.get("sort") ?? "rating_desc";
  const sort = isSearchSort(sortValue) ? sortValue : "rating_desc";
  const invalid =
    minPrice.error ||
    maxPrice.error ||
    minRating.error ||
    (minPrice.value !== null && maxPrice.value !== null && minPrice.value > maxPrice.value) ||
    amenities.length > 16 ||
    (propertyType !== "" && propertyType.length > 40) ||
    !isSearchSort(sortValue);

  return {
    filters: {
      minPrice: minPrice.value,
      maxPrice: maxPrice.value,
      propertyType,
      amenities,
      minRating: minRating.value,
      sort,
    },
    error: invalid ? "This search link contains invalid filters. Clear the filters and try again." : null,
  };
}

export function readPage(params: URLSearchParams): number {
  const raw = params.get("page");
  if (!raw || !/^\d+$/.test(raw)) return 1;
  const page = Number(raw);
  return Number.isSafeInteger(page) && page >= 1 && page <= 1000 ? page : 1;
}

export function validateSearchFilters(
  search: Search,
  filters: SearchFilters,
  propertyTypes?: string[],
  availableAmenities?: string[],
): string | null {
  if ((search.checkIn && !isCalendarDate(search.checkIn)) || (search.checkOut && !isCalendarDate(search.checkOut))) {
    return "Choose valid calendar dates.";
  }
  const searchError = validate(search);
  if (searchError) return searchError;
  if (filters.minPrice !== null && (filters.minPrice < 0 || filters.minPrice > 10000)) return "Minimum price must be between $0 and $10,000.";
  if (filters.maxPrice !== null && (filters.maxPrice < 0 || filters.maxPrice > 10000)) return "Maximum price must be between $0 and $10,000.";
  if (filters.minPrice !== null && filters.maxPrice !== null && filters.minPrice > filters.maxPrice) {
    return "Minimum price cannot be greater than maximum price.";
  }
  if (filters.minRating !== null && (filters.minRating < 0 || filters.minRating > 5)) return "Minimum rating must be between 0 and 5.";
  if (!SORT_VALUES.includes(filters.sort)) return "Choose a valid sort order.";
  if (filters.amenities.length > 16) return "Choose no more than 16 amenities.";
  if (propertyTypes && filters.propertyType && !propertyTypes.includes(filters.propertyType)) {
    return "Choose a property type from the available categories.";
  }
  if (availableAmenities && filters.amenities.some((amenity) => !availableAmenities.includes(amenity))) {
    return "Choose amenities from the available list.";
  }
  return null;
}

export function buildSearchRequest(search: Search, filters: SearchFilters, page = 1): SearchRequest {
  const request: SearchRequest = {
    sort: filters.sort,
    page,
    page_size: SEARCH_PAGE_SIZE,
  };
  if (search.city.trim()) request.city = search.city.trim();
  if (search.checkIn && search.checkOut) {
    request.check_in = search.checkIn;
    request.check_out = search.checkOut;
  }
  if (search.guests > 0) request.guests = search.guests;
  if (filters.minPrice !== null) request.min_price = filters.minPrice;
  if (filters.maxPrice !== null) request.max_price = filters.maxPrice;
  if (filters.propertyType) request.property_type = filters.propertyType;
  if (filters.amenities.length) request.amenities = [...new Set(filters.amenities)].sort();
  if (filters.minRating !== null) request.min_rating = filters.minRating;
  return request;
}

export function writeSearchParams(search: Search, filters: SearchFilters, page = 1): URLSearchParams {
  const params = new URLSearchParams(toQuery(search));
  if (filters.minPrice !== null) params.set("min_price", String(filters.minPrice));
  if (filters.maxPrice !== null) params.set("max_price", String(filters.maxPrice));
  if (filters.propertyType) params.set("property_type", filters.propertyType);
  for (const amenity of [...new Set(filters.amenities)].sort()) params.append("amenities", amenity);
  if (filters.minRating !== null) params.set("min_rating", String(filters.minRating));
  if (filters.sort !== "rating_desc") params.set("sort", filters.sort);
  if (page > 1) params.set("page", String(page));
  return params;
}

export function preserveFilterParams(next: URLSearchParams, current: URLSearchParams): URLSearchParams {
  for (const key of FILTER_QUERY_KEYS) {
    for (const value of current.getAll(key)) next.append(key, value);
  }
  return next;
}
