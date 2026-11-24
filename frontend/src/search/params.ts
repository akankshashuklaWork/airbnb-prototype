/** The search the header builds. It lives in the page address (?city=&check_in=&check_out=&guests=), so a refresh, the back
 *  button and a shared link all keep it, and the property search can read the same names (services/property-service). */
export interface Search {
  city: string;
  checkIn: string; // yyyy-mm-dd or ""
  checkOut: string;
  guests: number; // 0 = not chosen
}

export const MAX_NIGHTS = 30; // same limits as POST /properties/search
export const MAX_GUESTS = 16;
export const EMPTY: Search = { city: "", checkIn: "", checkOut: "", guests: 0 };

const DAY = 86_400_000;
const day = (iso: string) => Date.parse(`${iso}T00:00:00Z`);
export const today = () => new Date().toISOString().slice(0, 10);

export function readSearch(p: URLSearchParams): Search {
  const guests = Number(p.get("guests"));
  return {
    city: (p.get("city") ?? "").slice(0, 80),
    checkIn: /^\d{4}-\d{2}-\d{2}$/.test(p.get("check_in") ?? "") ? p.get("check_in")! : "",
    checkOut: /^\d{4}-\d{2}-\d{2}$/.test(p.get("check_out") ?? "") ? p.get("check_out")! : "",
    guests: Number.isInteger(guests) && guests >= 1 && guests <= MAX_GUESTS ? guests : 0,
  };
}

export function toQuery(s: Search): string {
  const q = new URLSearchParams();
  if (s.city.trim()) q.set("city", s.city.trim());
  if (s.checkIn && s.checkOut) {
    q.set("check_in", s.checkIn);
    q.set("check_out", s.checkOut);
  }
  if (s.guests) q.set("guests", String(s.guests));
  return q.toString();
}

/** The first problem the property search would refuse, in words, or null. */
export function validate(s: Search, now = today()): string | null {
  if (s.city.trim().length > 80) return "The place name is too long (80 characters at most).";
  if (!s.checkIn !== !s.checkOut) return "Choose both a check-in and a check-out date, or neither.";
  if (s.checkIn && s.checkOut) {
    if (s.checkIn < now) return "Check-in cannot be in the past.";
    const nights = (day(s.checkOut) - day(s.checkIn)) / DAY;
    if (nights < 1) return "Check-out must be after check-in.";
    if (nights > MAX_NIGHTS) return `You can search up to ${MAX_NIGHTS} nights at a time.`;
  }
  return null;
}

const SHORT = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
export const label = (iso: string) => (iso ? SHORT.format(day(iso)) : "");

export function summary(s: Search) {
  return {
    where: s.city.trim() || "Anywhere",
    checkIn: label(s.checkIn) || "Add date",
    checkOut: label(s.checkOut) || "Add date",
    guests: s.guests ? `${s.guests} guest${s.guests === 1 ? "" : "s"}` : "Add guests",
  };
}
