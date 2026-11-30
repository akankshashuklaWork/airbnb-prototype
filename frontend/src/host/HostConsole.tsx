import { Building2, ChevronLeft } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Button, EmptyState, TextField } from "../ui";
import { AvailabilityCalendar } from "./AvailabilityCalendar";
import { useLiveProperty } from "./live";
import { Reservations } from "./Reservations";
import { money, Pagination, QueryError, useHostQuery } from "./data";
import { PropertyReviews } from "../reviews/PropertyReviewsPage";
import { HostActivity } from "../dashboard/ActivityAnalytics";
import { ListingEditor, PROPERTY_TYPES, type ListingDetails } from "./ListingEditor";

const PAGE_SIZE = 6;
interface Listing { property_id: string; title: string; city: string; state: string; nightly_price: number; capacity: number; status?: string }

export function HostConsole() {
  const { session } = useAuth();
  return session ? <HostListings key={session.user.id} hostId={session.user.id} /> : null;
}

function HostListings({ hostId }: { hostId: string }) {
  const [params, setParams] = useSearchParams();
  const page = Math.min(10000, Math.max(1, Math.floor(Number(params.get("page"))) || 1));
  const [selected, setSelected] = useState<Listing | null>(null);
  const [creating, setCreating] = useState(false);
  const city = params.get("city") ?? "";
  const kind = params.get("type") ?? "";
  const [cityDraft, setCityDraft] = useState(city);
  const filters = { ...(city ? { city } : {}), ...(kind ? { property_type: kind } : {}) };
  const query = useHostQuery<Listing[]>("/properties/search", { host_id: hostId, ...filters, page, page_size: PAGE_SIZE });
  const update = (next: Record<string, string>) => {
    const merged: Record<string, string> = { ...(city ? { city } : {}), ...(kind ? { type: kind } : {}), page: "1", ...next };
    setParams(Object.fromEntries(Object.entries(merged).filter(([, value]) => value !== "")));
  };
  const back = () => { setSelected(null); query.reload(); };
  if (creating) return <section className="space-y-6">
    <Button variant="ghost" onClick={() => setCreating(false)}><span className="inline-flex items-center gap-2"><ChevronLeft aria-hidden="true" className="size-4" />All listings</span></Button>
    <ListingEditor onCancel={() => setCreating(false)} onSaved={() => { setCreating(false); query.reload(); }} />
  </section>;
  if (selected) return <PropertyWorkspace key={selected.property_id} listing={selected} onBack={back} />;
  return <section className="space-y-6">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><h1 className="text-h1 font-semibold">Your listings</h1><p className="mt-2 text-ink-2">Manage reservations and available nights for each place.</p></div>
      <Button onClick={() => setCreating(true)}>Add a listing</Button>
    </div>
    <HostActivity hostId={hostId} />
    <form role="search" aria-label="Filter your listings" className="flex flex-wrap items-end gap-3" onSubmit={event => { event.preventDefault(); update({ city: cityDraft.trim() }); }}>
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
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{query.result.data.map(listing => <article key={listing.property_id} className="flex flex-col rounded-lg border border-line p-6">
          <Building2 aria-hidden="true" className="mb-5 size-8 text-accent" />
          <h2 className="text-h3 font-semibold break-words">{listing.title}</h2>
          {listing.status && listing.status !== "ACTIVE" && <p className="mt-1 text-caption font-medium text-ink-2">{listing.status === "DRAFT" ? "Draft, hidden from guests" : "Inactive, hidden from guests"}</p>}
          <p className="mt-1 text-small text-ink-2">{listing.city}, {listing.state} · Up to {listing.capacity} guests</p>
          <p className="mb-6 mt-4"><span className="font-semibold tabular-nums">{money(listing.nightly_price)}</span><span className="text-small text-ink-2"> / night</span></p>
          <Button className="mt-auto" variant="secondary" onClick={() => setSelected(listing)} aria-label={`Manage listing: ${listing.title}`}>Manage listing</Button>
        </article>)}</div>}
      <Pagination page={page} size={PAGE_SIZE} total={query.result.page?.total ?? query.result.data.length} onChange={p => update({ page: String(p) })} />
    </>}
  </section>;
}

function PropertyWorkspace({ listing: initial, onBack }: { listing: Listing; onBack: () => void }) {
  const [view, setView] = useState<"reservations" | "calendar" | "reviews" | "details">("reservations");
  const [listing, setListing] = useState<Listing>(initial);
  useLiveProperty(listing.property_id);
  const saved = (details: ListingDetails) => setListing({ property_id: details.property_id, title: details.title, city: details.city, state: details.state, nightly_price: details.nightly_price, capacity: details.capacity, status: details.status });
  return <section className="space-y-6">
    <Button variant="ghost" onClick={onBack}><span className="inline-flex items-center gap-2"><ChevronLeft aria-hidden="true" className="size-4" />All listings</span></Button>
    <div><h1 className="text-h1 font-semibold break-words">{listing.title}</h1><p className="mt-2 text-ink-2">{listing.city}, {listing.state}</p></div>
    <nav aria-label="Listing management" className="flex flex-wrap gap-2 border-b border-line pb-3">
      {(["reservations", "calendar", "reviews", "details"] as const).map(tab => <Button key={tab} variant={view === tab ? "primary" : "ghost"} aria-current={view === tab ? "page" : undefined} onClick={() => setView(tab)}>{tab === "calendar" ? "Calendar" : tab === "reviews" ? "Reviews" : tab === "details" ? "Details" : "Reservations"}</Button>)}
    </nav>
    {view === "reservations" ? <Reservations propertyId={listing.property_id} /> : view === "calendar" ? <AvailabilityCalendar propertyId={listing.property_id} /> : view === "details" ? <ListingEditor propertyId={listing.property_id} onSaved={details => { saved(details); setView("reservations"); }} onCancel={() => setView("reservations")} onDeleted={onBack} /> : <section className="max-w-3xl"><h2 className="text-h2 font-semibold">Guest reviews</h2><PropertyReviews propertyId={listing.property_id} /></section>}
  </section>;
}
