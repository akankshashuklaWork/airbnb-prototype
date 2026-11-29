import { Building2, ChevronLeft } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Button, EmptyState } from "../ui";
import { AvailabilityCalendar } from "./AvailabilityCalendar";
import { useLiveProperty } from "./live";
import { Reservations } from "./Reservations";
import { money, Pagination, QueryError, useHostQuery } from "./data";
import { PropertyReviews } from "../reviews/PropertyReviewsPage";
import { HostActivity } from "../dashboard/ActivityAnalytics";

const PAGE_SIZE = 6;
interface Listing { property_id: string; title: string; city: string; state: string; nightly_price: number; capacity: number }

export function HostConsole() {
  const { session } = useAuth();
  return session ? <HostListings key={session.user.id} hostId={session.user.id} /> : null;
}

function HostListings({ hostId }: { hostId: string }) {
  const [params, setParams] = useSearchParams();
  const page = Math.min(10000, Math.max(1, Math.floor(Number(params.get("page"))) || 1));
  const [selected, setSelected] = useState<Listing | null>(null);
  const query = useHostQuery<Listing[]>("/properties/search", { host_id: hostId, page, page_size: PAGE_SIZE });
  if (selected) return <PropertyWorkspace key={selected.property_id} listing={selected} onBack={() => setSelected(null)} />;
  return <section className="space-y-6">
    <div><h1 className="text-h1 font-semibold">Your listings</h1><p className="mt-2 text-ink-2">Manage reservations and available nights for each place.</p></div>
    <HostActivity hostId={hostId} />
    {query.error ? <QueryError error={query.error} retry={query.reload} /> : !query.result ? <p role="status">Loading your listings…</p> : <>
      {query.result.data.length === 0 ? <EmptyState title="No listings to show" description="Your properties will appear here once they have been added." /> :
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{query.result.data.map(listing => <article key={listing.property_id} className="flex flex-col rounded-lg border border-line p-6">
          <Building2 aria-hidden="true" className="mb-5 size-8 text-accent" />
          <h2 className="text-h3 font-semibold break-words">{listing.title}</h2>
          <p className="mt-1 text-small text-ink-2">{listing.city}, {listing.state} · Up to {listing.capacity} guests</p>
          <p className="mb-6 mt-4"><span className="font-semibold tabular-nums">{money(listing.nightly_price)}</span><span className="text-small text-ink-2"> / night</span></p>
          <Button className="mt-auto" variant="secondary" onClick={() => setSelected(listing)} aria-label={`Manage listing: ${listing.title}`}>Manage listing</Button>
        </article>)}</div>}
      <Pagination page={page} size={PAGE_SIZE} total={query.result.page?.total ?? query.result.data.length} onChange={p => setParams({ page: String(p) })} />
    </>}
  </section>;
}

function PropertyWorkspace({ listing, onBack }: { listing: Listing; onBack: () => void }) {
  const [view, setView] = useState<"reservations" | "calendar" | "reviews">("reservations");
  useLiveProperty(listing.property_id);
  return <section className="space-y-6">
    <Button variant="ghost" onClick={onBack}><span className="inline-flex items-center gap-2"><ChevronLeft aria-hidden="true" className="size-4" />All listings</span></Button>
    <div><h1 className="text-h1 font-semibold break-words">{listing.title}</h1><p className="mt-2 text-ink-2">{listing.city}, {listing.state}</p></div>
    <nav aria-label="Listing management" className="flex flex-wrap gap-2 border-b border-line pb-3">
      {(["reservations", "calendar", "reviews"] as const).map(tab => <Button key={tab} variant={view === tab ? "primary" : "ghost"} aria-current={view === tab ? "page" : undefined} onClick={() => setView(tab)}>{tab === "calendar" ? "Calendar" : tab === "reviews" ? "Reviews" : "Reservations"}</Button>)}
    </nav>
    {view === "reservations" ? <Reservations propertyId={listing.property_id} /> : view === "calendar" ? <AvailabilityCalendar propertyId={listing.property_id} /> : <section className="max-w-3xl"><h2 className="text-h2 font-semibold">Guest reviews</h2><PropertyReviews propertyId={listing.property_id} /></section>}
  </section>;
}
