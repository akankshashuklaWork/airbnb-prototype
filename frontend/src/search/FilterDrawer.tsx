import { Minus, Plus, X } from "lucide-react";
import { createPortal } from "react-dom";
import { useEffect, useId, useRef, type KeyboardEvent, type RefObject } from "react";
import { ApiError } from "../lib/api";
import { Button, DateRangePicker, ErrorState } from "../ui";
import { MAX_GUESTS, today, type Search } from "./params";
import type { SearchFilters } from "./filterParams";
import type { PropertySearchRow, SearchFacets } from "./searchData";
import type { SearchRequestState } from "./useSearchRequest";

interface Props {
  open: boolean;
  search: Search;
  filters: SearchFilters;
  facets?: SearchFacets;
  facetsLoading: boolean;
  facetsError?: ApiError;
  retryFacets: () => void;
  preview: SearchRequestState<PropertySearchRow[]>;
  validationError: string | null;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
  onSearchChange: (search: Search) => void;
  onFiltersChange: (filters: SearchFilters) => void;
  onApply: () => void;
  onClear: () => void;
  onClose: () => void;
}

function titleCase(value: string): string {
  return value.toLowerCase().replace(/(^|[_\s])\w/g, (letter) => letter.toUpperCase()).replaceAll("_", " ");
}

export function FilterDrawer({
  open,
  search,
  filters,
  facets,
  facetsLoading,
  facetsError,
  retryFacets,
  preview,
  validationError,
  returnFocusRef,
  onSearchChange,
  onFiltersChange,
  onApply,
  onClear,
  onClose,
}: Props) {
  const headingId = useId();
  const drawer = useRef<HTMLDivElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  const priceMin = Math.max(0, Math.min(10000, facets?.price?.min ?? 0));
  const priceMax = Math.max(priceMin, Math.min(10000, facets?.price?.max ?? 10000));
  const maxValue = Math.max(priceMin, Math.min(priceMax, filters.maxPrice ?? priceMax));
  const minValue = Math.min(maxValue, Math.max(priceMin, filters.minPrice ?? priceMin));
  const previewCount = preview.result?.page?.total ?? preview.result?.data.length;
  const previewLabel = previewCount === undefined ? "results" : `${previewCount} ${previewCount === 1 ? "stay" : "stays"}`;
  const priceDescription = filters.minPrice !== null || filters.maxPrice !== null
    ? [filters.minPrice !== null ? `From $${minValue}` : "", filters.maxPrice !== null ? `up to $${maxValue}` : ""].filter(Boolean).join(" ")
    : facets?.price ? `Available prices: $${priceMin} to $${priceMax}` : "Set a nightly price range";

  useEffect(() => {
    if (open) {
      document.body.style.overflow = "hidden";
      closeButton.current?.focus();
    } else if (wasOpen.current) {
      document.body.style.overflow = "";
      returnFocusRef.current?.focus();
    }
    wasOpen.current = open;
    return () => {
      document.body.style.overflow = "";
    };
  }, [open, returnFocusRef]);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
      return;
    }
    if (event.key !== "Tab" || !drawer.current) return;
    const items = [...drawer.current.querySelectorAll<HTMLElement>(
      'button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
    )];
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  if (!open) return null;

  const updateAmenity = (amenity: string, selected: boolean) => {
    const amenities = selected
      ? [...new Set([...filters.amenities, amenity])]
      : filters.amenities.filter((value) => value !== amenity);
    onFiltersChange({ ...filters, amenities });
  };

  const updateGuests = (delta: number) => {
    onSearchChange({ ...search, guests: Math.max(0, Math.min(MAX_GUESTS, search.guests + delta)) });
  };

  const updateMinPrice = (value: number) => {
    onFiltersChange({
      ...filters,
      minPrice: value <= priceMin ? null : value,
      maxPrice: value > maxValue ? (value >= priceMax ? null : value) : filters.maxPrice,
    });
  };

  const updateMaxPrice = (value: number) => {
    onFiltersChange({
      ...filters,
      minPrice: value < minValue ? (value <= priceMin ? null : value) : filters.minPrice,
      maxPrice: value >= priceMax ? null : value,
    });
  };

  return createPortal(
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 sm:justify-end"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={drawer}
        role="dialog"
        aria-modal="true"
        aria-labelledby={headingId}
        onKeyDown={onKeyDown}
        className="flex max-h-[92dvh] w-full flex-col rounded-t-2xl bg-surface shadow-xl sm:h-full sm:max-h-none sm:max-w-lg sm:rounded-l-2xl sm:rounded-tr-none"
      >
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <h2 id={headingId} className="text-h2 font-semibold">Filters</h2>
          <div className="flex items-center gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={onClear}>Clear all</Button>
            <button
              ref={closeButton}
              type="button"
              aria-label="Close filters"
              onClick={onClose}
              className="inline-flex size-11 items-center justify-center rounded-full hover:bg-surface-muted"
            >
              <X className="size-5" aria-hidden="true" />
            </button>
          </div>
        </div>
        <form
          className="flex min-h-0 flex-1 flex-col"
          onSubmit={(event) => {
            event.preventDefault();
            onApply();
          }}
        >
          <div className="flex-1 space-y-6 overflow-y-auto px-5 py-5">
            <section aria-labelledby={`${headingId}-price`} className="space-y-3">
              <h3 id={`${headingId}-price`} className="text-body font-semibold">Price per night</h3>
              <p className="text-small text-ink-2">{priceDescription}</p>
              <label className="block text-small">
                Minimum price
                <input
                  type="range"
                  aria-label="Minimum nightly price"
                  min={priceMin}
                  max={maxValue}
                  step="1"
                  value={minValue}
                  onChange={(event) => updateMinPrice(Number(event.target.value))}
                  className="mt-2 w-full accent-accent"
                />
              </label>
              <label className="block text-small">
                Maximum price
                <input
                  type="range"
                  aria-label="Maximum nightly price"
                  min={minValue}
                  max={priceMax}
                  step="1"
                  value={maxValue}
                  onChange={(event) => updateMaxPrice(Number(event.target.value))}
                  className="mt-2 w-full accent-accent"
                />
              </label>
            </section>

            <section aria-labelledby={`${headingId}-dates`} className="space-y-3">
              <h3 id={`${headingId}-dates`} className="text-body font-semibold">Dates</h3>
              <DateRangePicker
                start={search.checkIn}
                end={search.checkOut}
                min={today()}
                onChange={(checkIn, checkOut) => onSearchChange({ ...search, checkIn, checkOut })}
              />
            </section>

            <section aria-labelledby={`${headingId}-guests`} className="flex items-center justify-between gap-4">
              <div>
                <h3 id={`${headingId}-guests`} className="text-body font-semibold">Guests</h3>
                <p className="text-small text-ink-2">{search.guests ? `${search.guests} guest${search.guests === 1 ? "" : "s"}` : "Any number"}</p>
              </div>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  aria-label="Fewer guests"
                  disabled={search.guests === 0}
                  onClick={() => updateGuests(-1)}
                  className="inline-flex size-11 items-center justify-center rounded-full border border-line-input disabled:opacity-40"
                >
                  <Minus className="size-4" aria-hidden="true" />
                </button>
                <output aria-label="Guest count" aria-live="polite" className="min-w-16 text-center text-small">
                  {search.guests ? `${search.guests} guest${search.guests === 1 ? "" : "s"}` : "Any"}
                </output>
                <button
                  type="button"
                  aria-label="More guests"
                  disabled={search.guests >= MAX_GUESTS}
                  onClick={() => updateGuests(1)}
                  className="inline-flex size-11 items-center justify-center rounded-full border border-line-input disabled:opacity-40"
                >
                  <Plus className="size-4" aria-hidden="true" />
                </button>
              </div>
            </section>

            <section aria-labelledby={`${headingId}-types`} className="space-y-3">
              <h3 id={`${headingId}-types`} className="text-body font-semibold">Property type</h3>
              <label className="flex min-h-11 items-center gap-3 text-small">
                <input
                  type="radio"
                  name={`${headingId}-property-type`}
                  checked={!filters.propertyType}
                  onChange={() => onFiltersChange({ ...filters, propertyType: "" })}
                  className="size-4 accent-accent"
                />
                Any type
              </label>
              {(facets?.property_types ?? []).map(({ type }) => (
                <label key={type} className="flex min-h-11 items-center gap-3 text-small">
                  <input
                    type="radio"
                    name={`${headingId}-property-type`}
                    checked={filters.propertyType === type}
                    onChange={() => onFiltersChange({ ...filters, propertyType: type })}
                    className="size-4 accent-accent"
                  />
                  {titleCase(type)}
                </label>
              ))}
            </section>

            <section aria-labelledby={`${headingId}-amenities`} className="space-y-2">
              <h3 id={`${headingId}-amenities`} className="text-body font-semibold">Amenities</h3>
              {(facets?.amenities ?? []).map((amenity) => (
                <label key={amenity} className="flex min-h-11 items-center gap-3 text-small">
                  <input
                    type="checkbox"
                    checked={filters.amenities.includes(amenity)}
                    onChange={(event) => updateAmenity(amenity, event.target.checked)}
                    className="size-4 accent-accent"
                  />
                  {titleCase(amenity)}
                </label>
              ))}
              {facetsLoading && <p role="status" className="text-small text-ink-2">Loading filter options...</p>}
              {facetsError && (
                <ErrorState
                  message={facetsError.message}
                  traceId={facetsError.traceId}
                  onRetry={retryFacets}
                  className="px-4 py-6"
                />
              )}
            </section>

            <section className="grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-2 text-small font-medium">
                Minimum rating
                <select
                  aria-label="Minimum rating"
                  value={filters.minRating ?? ""}
                  onChange={(event) => onFiltersChange({
                    ...filters,
                    minRating: event.target.value === "" ? null : Number(event.target.value),
                  })}
                  className="min-h-11 rounded-md border border-line-input bg-surface px-3 text-body"
                >
                  <option value="">Any rating</option>
                  <option value="3">3 or higher</option>
                  <option value="4">4 or higher</option>
                  <option value="4.5">4.5 or higher</option>
                </select>
              </label>
              <label className="flex flex-col gap-2 text-small font-medium">
                Sort by
                <select
                  aria-label="Sort results"
                  value={filters.sort}
                  onChange={(event) => {
                    const sort = event.target.value;
                    if (sort === "rating_desc" || sort === "price_asc" || sort === "price_desc") {
                      onFiltersChange({ ...filters, sort });
                    }
                  }}
                  className="min-h-11 rounded-md border border-line-input bg-surface px-3 text-body"
                >
                  <option value="rating_desc">Top rated</option>
                  <option value="price_asc">Price: low to high</option>
                  <option value="price_desc">Price: high to low</option>
                </select>
              </label>
            </section>

            {validationError && <p role="alert" className="rounded-md bg-danger-bg px-3 py-2 text-small text-danger">{validationError}</p>}
            {preview.error && (
              <ErrorState
                message={preview.error.message}
                traceId={preview.error.traceId}
                onRetry={preview.retry}
                className="px-4 py-6"
              />
            )}
          </div>
          <div className="sticky bottom-0 flex items-center justify-between gap-4 border-t border-line bg-surface px-5 py-4">
            <p role="status" aria-live="polite" className="text-small text-ink-2">
              {preview.loading ? "Updating results..." : previewCount === undefined ? "Results update as filters change" : previewLabel}
            </p>
            <Button type="submit" size="lg" disabled={!!validationError}>
              {preview.loading ? "Show results" : previewCount === undefined ? "Show results" : `Show ${previewLabel}`}
            </Button>
          </div>
        </form>
      </div>
    </div>,
    document.body,
  );
}
