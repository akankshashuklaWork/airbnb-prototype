import { post } from "./api";
import { uuid } from "./uuid";

const SESSION_KEY = "airbnb-prototype.view-session";

export interface ViewedListing { property_id: string; host_id: string; city: string; property_type: string }

function viewSession(): string {
  const saved = sessionStorage.getItem(SESSION_KEY);
  if (saved && /^[A-Za-z0-9_-]{1,64}$/.test(saved)) return saved;
  const fresh = uuid();
  sessionStorage.setItem(SESSION_KEY, fresh);
  return fresh;
}

export function recordView(listing: ViewedListing, source: "search" | "detail" | "ai_recommendation", viewerId?: string): void {
  if (viewerId && viewerId === listing.host_id) return;
  const payload = { property_id: listing.property_id, host_id: listing.host_id, city: listing.city, property_type: listing.property_type, source };
  void post("/events/ingest", { event_type: "property.viewed", payload, session_id: viewSession() }).catch(() => undefined);
}
