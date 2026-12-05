import { ChevronLeft } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Button, EmptyState, TextField, useToast } from "../ui";
import { ApiError, post } from "../lib/api";
import { cn } from "../lib/cn";
import { generatedPhoto, illustrationPhoto } from "../lib/photo";
import { AvailabilityCalendar } from "./AvailabilityCalendar";
import { useLiveProperty } from "./live";
import { Reservations } from "./Reservations";
import { money, Pagination, QueryError, useHostQuery } from "./data";
import { PropertyReviews } from "../reviews/PropertyReviewsPage";
import { HostActivity } from "../dashboard/ActivityAnalytics";
import { ListingEditor, PROPERTY_TYPES, type ListingDetails } from "./ListingEditor";
import { PendingRequests } from "./PendingRequests";

const PAGE_SIZE = 6;
interface Listing { property_id: string; title: string; city: string; state: string; nightly_price: number; capacity: number; status?: string; property_type?: string }

export function HostConsole() {
  const { session } = useAuth();
  return session ? <HostListings key={session.user.id} hostId={session.user.id} /> : null;
}

function HostListings({ hostId }: { hostId: string }) {
  const [params, setParams] = useSearchParams();
  const page = Math.min(10000, Math.max(1, Math.floor(Number(params.get("page"))) || 1));
  const [selected, setSelected] = useState<Listing | null>(null);
  const [creating, setCreating] = useState(false);
  const listingsHeading = useRef<HTMLHeadingElement>(null);
  const returningToListings = useRef(false);
  useEffect(() => {
    if (!selected && returningToListings.current) {
      listingsHeading.current?.focus();
      returningToListings.current = false;
    }
  }, [selected]);
  const city = params.get("city") ?? "";
  const kind = params.get("type") ?? "";
  const [cityDraft, setCityDraft] = useState(city);
  const filters = { ...(city ? { city } : {}), ...(kind ? { property_type: kind } : {}) };
  const query = useHostQuery<Listing[]>("/properties/search", { host_id: hostId, ...filters, page, page_size: PAGE_SIZE });
  const update = (next: Record<string, string>) => {
    const merged: Record<string, string> = { ...(city ? { city } : {}), ...(kind ? { type: kind } : {}), page: "1", ...next };
    setParams(Object.fromEntries(Object.entries(merged).filter(([, value]) => value !== "")));
  };
  const back = () => { returningToListings.current = true; setSelected(null); query.reload(); };
  const toast = useToast();
  const [opening, setOpening] = useState(false);
  const review = async (propertyId: string) => {
    if (opening) return;
    setOpening(true);
    try {
      const { data } = await post<ListingDetails & { property_type: string }>("/properties/get", { property_id: propertyId });
      setSelected({ property_id: data.property_id, title: data.title, city: data.city, state: data.state, nightly_price: data.nightly_price, capacity: data.capacity, status: data.status, property_type: data.property_type });
    } catch (error) {
      const failure = error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Could not open this listing.");
      toast.show({ title: "Could not open this listing", description: failure.message, tone: "error" });
    } finally {
      setOpening(false);
    }
  };
  if (creating) return <section className="space-y-6">
    <Button variant="ghost" onClick={() => setCreating(false)}><span className="inline-flex items-center gap-2"><ChevronLeft aria-hidden="true" className="size-4" />All listings</span></Button>
    <ListingEditor onCancel={() => setCreating(false)} onSaved={() => { setCreating(false); query.reload(); }} />
  </section>;
  if (selected) return <PropertyWorkspace key={selected.property_id} listing={selected} onBack={back} />;
  return <section className="space-y-8">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><h1 ref={listingsHeading} tabIndex={-1} className="text-h1 font-semibold">Your listings</h1><p className="mt-2 text-ink-2">Manage reservations and available nights for each place.</p></div>
      <Button onClick={() => setCreating(true)}>Add a listing</Button>
    </div>
    <PendingRequests hostId={hostId} onReview={propertyId => void review(propertyId)} />
    <form role="search" aria-label="Filter your listings" className="flex flex-wrap items-end gap-3 rounded-xl border border-line bg-surface p-4 shadow-sm" onSubmit={event => { event.preventDefault(); update({ city: cityDraft.trim() }); }}>
      <TextField label="City" value={cityDraft} maxLength={80} onChange={event => setCityDraft(event.target.value)} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor="listing-type-filter" className="text-small font-medium text-ink">Property type</label>
        <select id="listing-type-filter" className="min-h-11 rounded-md border border-line-input bg-surface px-3 text-body text-ink" value={kind} onChange={event => update({ type: event.target.value })}>
          <option value="">All types</option>
          {PROPERTY_TYPES.map(value => <option key={value} value={value}>{value.charAt(0) + value.slice(1).toLowerCase()}</option>)}
        </select>
      </div>
      <Button type="submit" variant="secondary">Apply filters</Button>
      {(city || kind) && <Button variant="ghost" onClick={() => { setCityDraft(""); setParams({}); }}>Clear filters</Button>}
    </form>
    {query.error ? <QueryError error={query.error} retry={query.reload} /> : !query.result ? <p role="status">Loading your listings…</p> : <>
      {query.result.data.length === 0 ? <EmptyState title="No listings to show" description={city || kind ? "No listing matches these filters." : "Add your first listing to start taking reservations."} /> :
        <div className="grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">{query.result.data.map(listing => <ListingCard key={listing.property_id} listing={listing} onManage={() => setSelected(listing)} />)}</div>}
      <Pagination page={page} size={PAGE_SIZE} total={query.result.page?.total ?? query.result.data.length} onChange={p => update({ page: String(p) })} />
    </>}
    <div className="border-t border-line pt-8 [&>section]:border-b-0 [&>section]:pb-0"><HostActivity hostId={hostId} /></div>
  </section>;
}

/** A listing as a photo card, like the guest search results. The photo is a demo picture chosen by property type (the listing data carries none). */
function ListingCard({ listing, onManage }: { listing: Listing; onManage: () => void }) {
  const hidden = listing.status && listing.status !== "ACTIVE";
  return <article className="group flex flex-col gap-3">
    <div className="relative overflow-hidden rounded-xl bg-surface-muted">
      <img src={generatedPhoto(listing.property_id, 0, listing.property_type)} alt="" loading="lazy" width={400} height={300}
        onError={event => { if (!event.currentTarget.src.startsWith("data:")) event.currentTarget.src = illustrationPhoto(listing.property_id); }}
        className={cn("aspect-[4/3] w-full object-cover transition-transform duration-300 motion-reduce:transition-none [@media(hover:hover)]:group-hover:scale-[1.03]", hidden && "opacity-70")} />
      {hidden && <p className="absolute left-3 top-3 rounded-full bg-surface px-3 py-1 text-caption font-medium text-ink shadow-sm">{listing.status === "DRAFT" ? "Draft, hidden from guests" : "Inactive, hidden from guests"}</p>}
    </div>
    <div>
      <h2 className="text-body font-semibold break-words">{listing.title}</h2>
      <p className="text-small text-ink-2">{listing.city}, {listing.state} · Up to {listing.capacity} guests</p>
      <p className="mt-1"><span className="font-semibold tabular-nums">{money(listing.nightly_price)}</span><span className="text-small text-ink-2"> / night</span></p>
    </div>
    <Button className="mt-auto" variant="secondary" onClick={onManage} aria-label={`Manage listing: ${listing.title}`}>Manage listing</Button>
  </article>;
}

function PropertyWorkspace({ listing: initial, onBack }: { listing: Listing; onBack: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  const [view, setView] = useState<"reservations" | "calendar" | "reviews" | "details">("reservations");
  const [listing, setListing] = useState<Listing>(initial);
  useLiveProperty(listing.property_id);
  const saved = (details: ListingDetails) => setListing({ property_type: details.property_type, property_id: details.property_id, title: details.title, city: details.city, state: details.state, nightly_price: details.nightly_price, capacity: details.capacity, status: details.status });
  return <section className="space-y-6">
    <Button variant="ghost" onClick={onBack}><span className="inline-flex items-center gap-2"><ChevronLeft aria-hidden="true" className="size-4" />All listings</span></Button>
    <div className="flex items-center gap-4">
      <img src={generatedPhoto(listing.property_id, 0, listing.property_type)} alt="" width={96} height={72}
        onError={event => { if (!event.currentTarget.src.startsWith("data:")) event.currentTarget.src = illustrationPhoto(listing.property_id); }}
        className="hidden aspect-[4/3] w-24 flex-none rounded-xl object-cover sm:block" />
      <div className="min-w-0"><h1 ref={heading} tabIndex={-1} className="text-h1 font-semibold break-words">{listing.title}</h1><p className="mt-1 text-ink-2">{listing.city}, {listing.state}</p></div>
    </div>
    <nav aria-label="Listing management" className="-mx-1 flex gap-6 overflow-x-auto border-b border-line px-1">
      {(["reservations", "calendar", "reviews", "details"] as const).map(tab => <button key={tab} type="button" aria-current={view === tab ? "page" : undefined} onClick={() => setView(tab)}
        className={cn("-mb-px min-h-11 border-b-2 px-1 pb-1 text-body font-medium transition-colors duration-150 focus-visible:rounded-md", view === tab ? "border-ink text-ink" : "border-transparent text-ink-2 hover:border-line-input hover:text-ink")}>
        {tab === "calendar" ? "Calendar" : tab === "reviews" ? "Reviews" : tab === "details" ? "Details" : "Reservations"}</button>)}
    </nav>
    {view === "reservations" ? <Reservations propertyId={listing.property_id} /> : view === "calendar" ? <AvailabilityCalendar propertyId={listing.property_id} /> : view === "details" ? <ListingEditor propertyId={listing.property_id} onSaved={details => { saved(details); setView("reservations"); }} onCancel={() => setView("reservations")} onDeleted={onBack} /> : <section className="max-w-3xl"><h2 className="text-h2 font-semibold">Guest reviews</h2><PropertyReviews propertyId={listing.property_id} /></section>}
  </section>;
}
