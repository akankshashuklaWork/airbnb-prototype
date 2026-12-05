import { useState } from "react";
import { PropertyName, PropertyTitleProvider } from "../assistant/RecommendedPlace";
import { Button } from "../ui";
import { money, Pagination, QueryError, shortDate, useHostQuery } from "./data";

const PAGE_SIZE = 5;
interface PendingRequest {
  reservation_id: string; property_id: string; check_in: string; check_out: string; guest_count: number;
  guest_message?: string | null; price_breakdown?: { total?: number };
}

export function PendingRequests({ hostId, onReview }: { hostId: string; onReview: (propertyId: string) => void }) {
  const [page, setPage] = useState(1);
  const query = useHostQuery<PendingRequest[]>("/bookings/byHost", { host_id: hostId, status: ["PENDING"], page, page_size: PAGE_SIZE });
  const total = query.result ? query.result.page?.total ?? query.result.data.length : 0;
  return <section aria-labelledby="pending-requests-title" className="space-y-4 rounded-xl border border-line bg-surface p-5 shadow-sm sm:p-6">
    <div>
      <h2 id="pending-requests-title" className="text-h2 font-semibold">Requests waiting for you</h2>
      <p className="mt-1 text-small text-ink-2">Booking requests across all your listings, oldest first.</p>
    </div>
    {query.error ? <QueryError error={query.error} retry={query.reload} />
      : !query.result ? <p role="status">Loading requests…</p>
      : total === 0 ? <p className="text-body text-ink-2">No requests are waiting. New requests appear here and on each listing’s Reservations tab.</p>
      : <>
        <p className="text-small font-medium">{total === 1 ? "1 request needs a decision" : `${total} requests need a decision`}</p>
        <PropertyTitleProvider>
          <ul className="divide-y divide-line">{query.result.data.map(request => <li key={request.reservation_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
            <div className="min-w-0">
              <h3 className="break-words font-semibold"><PropertyName propertyId={request.property_id} /></h3>
              <p className="text-small text-ink-2">{shortDate(request.check_in)} to {shortDate(request.check_out)} · {request.guest_count} {request.guest_count === 1 ? "guest" : "guests"}{typeof request.price_breakdown?.total === "number" && ` · ${money(request.price_breakdown.total)} total`}</p>
              {request.guest_message && <p className="mt-1 max-w-prose break-words text-small text-ink-2">Guest message: {request.guest_message}</p>}
            </div>
            <Button variant="secondary" onClick={() => onReview(request.property_id)}>Review request<span className="sr-only"> for {shortDate(request.check_in)} to {shortDate(request.check_out)}</span></Button>
          </li>)}</ul>
        </PropertyTitleProvider>
        <Pagination page={page} size={PAGE_SIZE} total={total} onChange={setPage} />
      </>}
  </section>;
}
