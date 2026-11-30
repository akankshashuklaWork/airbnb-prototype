import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ApiError, post } from "../lib/api";
import { useToast } from "../ui/Toast";
import { SlidersHorizontal } from "lucide-react";
import { Button, CategoryTab, EmptyState, ErrorState, PropertyCard, PropertyCardSkeleton } from "../ui";
import { DEFAULT_FILTERS, SEARCH_PAGE_SIZE, buildSearchRequest, readFilters, readPage, validateSearchFilters, writeSearchParams } from "../search/filterParams";
import { FilterDrawer } from "../search/FilterDrawer";
import { EMPTY, readSearch, type Search } from "../search/params";
import type { PropertySearchRow, SearchFacets } from "../search/searchData";
import { usePropertyFacets, usePropertySearch } from "../search/useSearchRequest";
import { propertyDetailHref } from "../property/detailData";
import { DestinationsRow } from "./DestinationsRow";

function titleCase(value: string): string {
  return value.toLowerCase().replace(/(^|[_\s])\w/g, (letter) => letter.toUpperCase()).replaceAll("_", " ");
}

function formatAvailability(value: PropertySearchRow["available_for_dates"]): string | undefined {
  if (!value) return undefined;
  const formatter = new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
  const date = (iso: string) => formatter.format(new Date(`${iso}T00:00:00Z`));
  return `Available ${date(value.check_in)} to ${date(value.check_out)}`;
}

function errorMessage(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  return new ApiError(0, "SAVE_FAILED", error instanceof Error ? error.message : "Could not update the saved stay.");
}

export function Home() {
  const { session, loading: authLoading } = useAuth();
  const { show } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const paramsKey = searchParams.toString();
  const params = useMemo(() => new URLSearchParams(paramsKey), [paramsKey]);
  const search = useMemo(() => readSearch(params), [params]);
  const parsedFilters = useMemo(() => readFilters(params), [params]);
  const filters = parsedFilters.filters;
  const page = useMemo(() => readPage(params), [params]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [draftSearch, setDraftSearch] = useState<Search>(EMPTY);
  const [draftFilters, setDraftFilters] = useState(DEFAULT_FILTERS);
  const [savedOverrides, setSavedOverrides] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState<Record<string, boolean>>({});
  const filterButton = useRef<HTMLButtonElement>(null);
  const facets = usePropertyFacets(!authLoading);
  const facetData: SearchFacets | undefined = facets.result?.data;
  const propertyTypes = facetData?.property_types.map(({ type }) => type);
  const validationError = parsedFilters.error ?? validateSearchFilters(
    search,
    filters,
    propertyTypes,
    facetData?.amenities,
  );
  const request = useMemo(() => buildSearchRequest(search, filters, page), [paramsKey]);
  const results = usePropertySearch(request, !authLoading && !validationError);
  const draftValidationError = validateSearchFilters(
    draftSearch,
    draftFilters,
    propertyTypes,
    facetData?.amenities,
  );
  const previewRequest = useMemo(
    () => buildSearchRequest(draftSearch, draftFilters),
    [draftSearch, draftFilters],
  );
  const preview = usePropertySearch(previewRequest, drawerOpen && !draftValidationError, 250);
  const total = results.result?.page?.total ?? results.result?.data.length ?? 0;
  const listings = results.result?.data ?? [];
  const filterCount = [
    filters.minPrice !== null || filters.maxPrice !== null,
    !!filters.propertyType,
    filters.amenities.length > 0,
    filters.minRating !== null,
    !!search.checkIn || !!search.checkOut,
    search.guests > 0,
    filters.sort !== "rating_desc",
  ].filter(Boolean).length;

  useEffect(() => {
    setSavedOverrides({});
  }, [paramsKey]);

  useEffect(() => {
    if (!results.result || page === 1) return;
    const lastPage = Math.max(1, Math.ceil((results.result.page?.total ?? 0) / SEARCH_PAGE_SIZE));
    if (page > lastPage) {
      setSearchParams(writeSearchParams(search, filters, lastPage), { replace: true });
    }
  }, [results.result, page, search, filters, setSearchParams]);

  const setPage = (nextPage: number) => setSearchParams(writeSearchParams(search, filters, nextPage));

  const openFilters = () => {
    setDraftSearch(search);
    setDraftFilters(filters);
    setDrawerOpen(true);
  };

  const closeFilters = () => setDrawerOpen(false);

  const applyFilters = () => {
    if (draftValidationError) return;
    setSearchParams(writeSearchParams(draftSearch, draftFilters));
    setDrawerOpen(false);
  };

  const changePropertyType = (propertyType: string) => {
    setSearchParams(writeSearchParams(search, { ...filters, propertyType }));
  };

  const toggleSaved = async (propertyId: string, nextSaved: boolean) => {
    if (session?.user.role !== "guest") {
      show({
        title: session ? "Guest account required" : "Log in to save stays",
        description: session ? "Only guest accounts can save properties." : "Sign in with a guest account to keep this stay in your saved list.",
        tone: "info",
      });
      return;
    }
    setSaving((current) => ({ ...current, [propertyId]: true }));
    try {
      const { data } = await post<{ saved: boolean }>("/properties/save", {
        property_id: propertyId,
        action: nextSaved ? "save" : "unsave",
      });
      if (typeof data?.saved !== "boolean") {
        throw new ApiError(502, "INVALID_RESPONSE", "The server returned an invalid saved-property response.");
      }
      setSavedOverrides((current) => ({ ...current, [propertyId]: data.saved }));
    } catch (error) {
      const failure = errorMessage(error);
      show({
        title: "Could not update saved stays",
        description: failure.traceId ? `${failure.message} Reference: ${failure.traceId}` : failure.message,
        tone: "error",
      });
    } finally {
      setSaving((current) => ({ ...current, [propertyId]: false }));
    }
  };

  const clearFromEmpty = () => {
    setSearchParams(writeSearchParams({ ...search, checkIn: "", checkOut: "", guests: 0 }, DEFAULT_FILTERS));
  };

  return (
    <section aria-labelledby="home-title" className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 id="home-title" className="text-h1 font-semibold">
            {search.city ? `Stays in ${search.city}` : "Explore stays"}
          </h1>
          <p role="status" aria-live="polite" className="mt-1 text-small text-ink-2">
            {authLoading || results.loading ? "Finding available stays..." : `${total} ${total === 1 ? "stay" : "stays"}`}
          </p>
        </div>
        <Button
          ref={filterButton}
          type="button"
          variant="secondary"
          aria-haspopup="dialog"
          aria-expanded={drawerOpen}
          onClick={openFilters}
        >
          <span className="inline-flex items-center gap-2">
            <SlidersHorizontal className="size-4" aria-hidden="true" />
            Filters{filterCount ? ` (${filterCount})` : ""}
          </span>
        </Button>
      </div>

      {!search.city && <DestinationsRow destinations={facetData?.cities ?? []} />}

      <div className="-mx-1 flex gap-4 overflow-x-auto border-b border-line px-1 sm:gap-6" role="group" aria-label="Property categories">
        <CategoryTab category="all" pressed={!filters.propertyType} onPressedChange={() => changePropertyType("")}>All stays</CategoryTab>
        {(facetData?.property_types ?? []).map(({ type }) => (
          <CategoryTab
            key={type}
            category={type}
            pressed={filters.propertyType === type}
            onPressedChange={(pressed) => changePropertyType(pressed ? type : "")}
          >
            {titleCase(type)}
          </CategoryTab>
        ))}
      </div>

      {facets.error && (
        <div role="status" className="flex flex-wrap items-center gap-3 text-small text-ink-2">
          <span>Category and amenity options could not be loaded.</span>
          <Button type="button" variant="secondary" size="sm" onClick={facets.retry}>Retry filters</Button>
        </div>
      )}

      <section aria-labelledby="results-heading" className="space-y-6">
        <h2 id="results-heading" className="sr-only">Search results</h2>
        {validationError ? (
          <div role="alert" className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-danger bg-danger-bg/40 p-5">
            <p className="text-body text-danger">{validationError}</p>
            <Button type="button" variant="secondary" onClick={clearFromEmpty}>Clear search filters</Button>
          </div>
        ) : results.error ? (
          <ErrorState message={results.error.message} traceId={results.error.traceId} onRetry={results.retry} />
        ) : authLoading || results.loading ? (
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" aria-label="Loading stays">
            {Array.from({ length: 8 }, (_, index) => <PropertyCardSkeleton key={index} />)}
          </div>
        ) : listings.length === 0 ? (
          <EmptyState
            title="No stays match your search"
            description="Try different dates or clear some filters to see more places."
            action={<Button type="button" variant="secondary" onClick={clearFromEmpty}>Clear filters</Button>}
          />
        ) : (
          <>
            <ul className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" aria-label="Search results">
              {listings.map((property) => (
                <li key={property.property_id}>
                  <PropertyCard
                    id={property.property_id}
                    title={property.title}
                    city={property.city}
                    state={property.state}
                    category={`${titleCase(property.property_type)}, ${property.capacity} guests`}
                    propertyType={property.property_type}
                    nightlyPrice={property.nightly_price}
                    rating={property.rating}
                    reviewCount={property.review_count}
                    availabilityText={formatAvailability(property.available_for_dates)}
                    images={property.images}
                    imageUrl={property.images[0]?.url}
                    imageAlt={property.images[0]?.alt_text}
                    saved={savedOverrides[property.property_id] ?? property.saved ?? false}
                    savePending={!!saving[property.property_id]}
                    onToggleSave={toggleSaved}
                    href={propertyDetailHref(property.property_id, search)}
                  />
                </li>
              ))}
            </ul>
            {total > SEARCH_PAGE_SIZE && (
              <nav aria-label="Search result pages" className="flex items-center justify-center gap-4">
                <Button type="button" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
                <span className="text-small text-ink-2">
                  Page {page} of {Math.ceil(total / SEARCH_PAGE_SIZE)}
                </span>
                <Button
                  type="button"
                  variant="secondary"
                  disabled={page * SEARCH_PAGE_SIZE >= total}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </Button>
              </nav>
            )}
          </>
        )}
      </section>

      <FilterDrawer
        open={drawerOpen}
        search={draftSearch}
        filters={draftFilters}
        facets={facetData}
        facetsLoading={facets.loading}
        facetsError={facets.error}
        retryFacets={facets.retry}
        preview={preview}
        validationError={draftValidationError}
        returnFocusRef={filterButton}
        onSearchChange={setDraftSearch}
        onFiltersChange={setDraftFilters}
        onApply={applyFilters}
        onClear={() => {
          setDraftSearch({ ...search, checkIn: "", checkOut: "", guests: 0 });
          setDraftFilters(DEFAULT_FILTERS);
        }}
        onClose={closeFilters}
      />
    </section>
  );
}
