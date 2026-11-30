import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ApiError, post } from "../lib/api";
import { Button, EmptyState, ErrorState, PropertyCard, PropertyCardSkeleton, useToast } from "../ui";

export const SAVED_PAGE_SIZE = 12;

interface SavedListing {
  property_id: string;
  title: string;
  property_type: string;
  city: string;
  state: string;
  nightly_price: number;
  rating: number;
  review_count: number;
  status: string;
  images: { url: string; alt_text: string }[];
}

const category = (value: string) => value.charAt(0) + value.slice(1).toLowerCase();

export function SavedPage() {
  const { session } = useAuth();
  if (session?.user.role !== "guest") {
    return <section className="mx-auto max-w-3xl">
      <h1 className="text-h1 font-semibold">Saved</h1>
      <EmptyState headingLevel={2} className="mt-6" title="Saved stays are for guest accounts" description="Sign in with a guest account to keep a list of places you like." />
    </section>;
  }
  return <SavedList key={session.user.id} />;
}

function SavedList() {
  const { show } = useToast();
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<SavedListing[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<ApiError | null>(null);
  const [pending, setPending] = useState<Record<string, boolean>>({});
  const [revision, setRevision] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const removedFocus = useRef<Element | null>(null);

  useEffect(() => {
    if ((items || error) && removedFocus.current) {
      const source = removedFocus.current;
      removedFocus.current = null;
      if (!source.isConnected && document.activeElement === document.body) heading.current?.focus();
    }
  }, [items, error]);

  const reload = useCallback(() => setRevision(value => value + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    setItems(null);
    post<SavedListing[]>("/properties/saved", { page, page_size: SAVED_PAGE_SIZE }, { signal: controller.signal }).then(
      result => {
        const count = result.page?.total ?? result.data.length;
        if (result.data.length === 0 && page > 1) { setPage(previous => previous - 1); return; }
        setItems(result.data);
        setTotal(count);
      },
      failure => {
        if (controller.signal.aborted) return;
        setError(failure instanceof ApiError ? failure : new ApiError(0, "UNKNOWN", "Could not load your saved stays."));
      },
    );
    return () => controller.abort();
  }, [page, revision]);

  async function unsave(propertyId: string) {
    const focused = document.activeElement;
    const source = focused instanceof HTMLButtonElement && focused.closest("[data-saved-property]")?.getAttribute("data-saved-property") === propertyId ? focused : null;
    setPending(previous => ({ ...previous, [propertyId]: true }));
    try {
      const { data } = await post<{ saved: boolean }>("/properties/save", { property_id: propertyId, action: "unsave" });
      if (data?.saved !== false) throw new ApiError(502, "INVALID_RESPONSE", "The server did not confirm the change.");
      show({ title: "Removed from saved", tone: "success" });
      if (source && (document.activeElement === source || document.activeElement === document.body)) removedFocus.current = source;
      reload();
    } catch (failure) {
      const problem = failure instanceof ApiError ? failure : new ApiError(0, "UNKNOWN", "Something went wrong.");
      show({ title: "Could not update saved stays", description: problem.traceId ? `${problem.message} Reference: ${problem.traceId}` : problem.message, tone: "error" });
    } finally {
      setPending(previous => ({ ...previous, [propertyId]: false }));
    }
  }

  const pages = Math.max(1, Math.ceil(total / SAVED_PAGE_SIZE));
  return <section className="mx-auto max-w-6xl">
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 ref={heading} tabIndex={-1} className="text-h1 font-semibold">Saved</h1>
        <p className="mt-2 text-ink-2" role="status">{items ? `${total} saved ${total === 1 ? "stay" : "stays"}` : "Loading your saved stays"}</p>
      </div>
    </div>
    <h2 className="sr-only">Saved stays</h2>
    {error ? <ErrorState className="mt-6" message={error.message} traceId={error.traceId} onRetry={reload} />
      : !items ? <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{Array.from({ length: 3 }, (_, index) => <PropertyCardSkeleton key={index} />)}</div>
      : items.length === 0 ? <EmptyState className="mt-6" title="No saved stays yet" description="Tap the heart on any stay to keep it here."
        action={<Link className="inline-flex min-h-11 items-center rounded-md bg-accent px-5 text-white" to="/">Explore stays</Link>} />
      : <>
        <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {items.map(item => <div key={item.property_id} data-saved-property={item.property_id}>
            <PropertyCard id={item.property_id} title={item.title} city={item.city} state={item.state} category={category(item.property_type)}
              nightlyPrice={item.nightly_price} rating={item.rating} reviewCount={item.review_count} saved
              savePending={pending[item.property_id]} onToggleSave={id => void unsave(id)} href={`/property/${encodeURIComponent(item.property_id)}`}
              imageUrl={item.images[0]?.url} imageAlt={item.images[0]?.alt_text} />
            {item.status !== "ACTIVE" && <p className="mt-2 text-small font-medium text-ink-2">Not taking bookings right now</p>}
          </div>)}
        </div>
        {pages > 1 && <nav aria-label="Pagination" className="mt-8 flex items-center justify-between gap-3 text-small">
          <Button variant="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</Button>
          <span>Page {page} of {pages}</span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
        </nav>}
      </>}
  </section>;
}
