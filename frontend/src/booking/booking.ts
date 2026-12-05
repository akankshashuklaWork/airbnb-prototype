import type { ReservationStatus } from "../ui/StatusPill";

export interface BookingRequest {
  property_id: string;
  check_in: string;
  check_out: string;
  guest_count: number;
  guest_message?: string;
}
export interface Listing {
  property_id: string;
  title: string;
  city: string;
  state: string;
  capacity: number;
  nightly_price: number;
  cleaning_fee: number;
  status: string;
  instant_book?: boolean;
  /** Returned by /properties/get; used only to show a photo beside the price. */
  images?: { url: string; alt_text?: string }[];
}
export interface Price {
  nights: number;
  nightly_price: number;
  subtotal: number;
  cleaning_fee: number;
  service_fee: number;
  total: number;
  currency: string;
}
export interface Reservation extends BookingRequest {
  reservation_id: string;
  guest_id?: string;
  review_prompt?: boolean;
  status: ReservationStatus;
  price_breakdown: Partial<Price>;
  history: { to_status: string; reason: string | null }[];
  cancelled_by?: string | null;
  cancellation_reason?: string | null;
  trace_id?: string;
}
export interface Attempt {
  key: string;
  request: BookingRequest;
  reservationId?: string;
}

const DAY = 86_400_000;
export const nightsBetween = (start: string, end: string) => (Date.parse(end) - Date.parse(start)) / DAY;
/** The guest's own calendar date (the API checks against its local date, not UTC, so UTC could be a day off for hours). */
export const today = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};
const validDate = (value: string) => /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value;
const DATE_FORMAT = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
export const formatDate = (date: string) => DATE_FORMAT.format(new Date(date));

export function validateTrip(trip: BookingRequest, capacity: number): string | null {
  if (!trip.check_in || !trip.check_out) return "Choose a check-in and check-out date.";
  if (!validDate(trip.check_in) || !validDate(trip.check_out)) return "Choose valid dates.";
  if (trip.check_in < today()) return "Check-in cannot be in the past.";
  const nights = nightsBetween(trip.check_in, trip.check_out);
  if (nights < 1) return "Check-out must be after check-in.";
  if (nights > 30) return "Choose a stay of up to 30 nights.";
  if (!Number.isInteger(trip.guest_count) || trip.guest_count < 1) return "Enter a whole number of guests, at least 1.";
  if (trip.guest_count > Math.min(capacity, 16)) return `This stay allows up to ${Math.min(capacity, 16)} guests.`;
  return null;
}

/**
 * One plain sentence about WHY a reservation ended, for the guest (ui-spec 8.1): the host's reason or "dates were taken"
 * for a declined request, and who cancelled and why for a cancelled one. Codes (HOST_DECLINED, DATES_NO_LONGER_AVAILABLE)
 * are never shown as-is; text the host or guest typed is shown as typed.
 */
export function outcomeNote(reservation: Pick<Reservation, "status" | "history" | "cancelled_by" | "cancellation_reason">): string | null {
  if (reservation.status === "DECLINED") {
    const reason = reservation.history?.slice().reverse().find(item => item.to_status === "DECLINED")?.reason;
    if (reason === "DATES_NO_LONGER_AVAILABLE") return "The dates were taken by another booking.";
    return reason && reason !== "HOST_DECLINED" ? `Reason from your host: ${reason}` : null;
  }
  if (reservation.status === "CANCELLED") {
    const by = reservation.cancelled_by === "guest" ? "Cancelled by you." : reservation.cancelled_by === "host" ? "Cancelled by your host." : null;
    const why = reservation.cancellation_reason?.trim();
    return [by, why ? `Reason: ${why}` : null].filter(Boolean).join(" ") || null;
  }
  return null;
}

/** BR-04 estimate in cents; only the worker's persisted price is authoritative. */
export function estimatePrice(nights: number, nightly: number, cleaning: number): Price {
  const nightlyCents = Math.round(nightly * 100);
  const subtotal = nights * nightlyCents;
  const cleaningCents = Math.round(cleaning * 100);
  const service = Math.round(subtotal / 10);
  return { nights, nightly_price: nightlyCents / 100, subtotal: subtotal / 100, cleaning_fee: cleaningCents / 100, service_fee: service / 100, total: (subtotal + cleaningCents + service) / 100, currency: "USD" };
}

const storageKey = (guestId: string, propertyId: string) => `airbnb-prototype.booking:${guestId}:${propertyId}`;
export function readAttempt(guestId: string, propertyId: string): Attempt | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey(guestId, propertyId)) ?? "null");
    return saved?.request?.property_id === propertyId && typeof saved.key === "string" ? saved : null;
  } catch { return null; }
}
export function saveAttempt(guestId: string, propertyId: string, attempt: Attempt | null) {
  try {
    const key = storageKey(guestId, propertyId);
    if (attempt) sessionStorage.setItem(key, JSON.stringify(attempt));
    else sessionStorage.removeItem(key);
  } catch { /* The current page still keeps the request and key when storage is unavailable. */ }
}
