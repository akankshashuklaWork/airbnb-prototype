import { ChevronLeft, ChevronRight, LockKeyhole, CalendarCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ApiError } from "../lib/api";
import { cn } from "../lib/cn";
import { Button, TextField, useToast } from "../ui";
import { addDays, date, iso, mutate, propertyChanged, QueryError, shortDate, useHostQuery } from "./data";

interface Interval { start_date: string; end_date: string }
interface Availability { availability_version: number; blocked: (Interval & { availability_id: string })[]; reserved: Interval[] }
const monthAfter = (month: string, step: number) => { const d = date(month); return iso(new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + step, 1))); };
const overlaps = (a: string, b: string, interval: Interval) => a < interval.end_date && b > interval.start_date;
const LONG = new Intl.DateTimeFormat("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });

export function AvailabilityCalendar({ propertyId }: { propertyId: string }) {
  const today = iso(new Date());
  const [month, setMonth] = useState(`${today.slice(0, 8)}01`);
  const [start, setStart] = useState("");
  const [last, setLast] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const submitting = useRef(false);
  const drag = useRef<string | null>(null);
  const dragged = useRef(false);
  const anchor = useRef<string | null>(null);
  const toast = useToast();
  const end = monthAfter(month, 1);
  const query = useHostQuery<Availability>("/properties/availability", { action: "QUERY", property_id: propertyId, start_date: month, end_date: end }, propertyId);
  const data = query.result?.data;
  useEffect(() => {
    const stop = () => { drag.current = null; };
    window.addEventListener("pointerup", stop); window.addEventListener("pointercancel", stop);
    return () => { window.removeEventListener("pointerup", stop); window.removeEventListener("pointercancel", stop); };
  }, []);
  const changeMonth = (step: number) => { setMonth(monthAfter(month, step)); setStart(""); setLast(""); setError(null); anchor.current = null; };
  const stateFor = (d: string) => data?.reserved.some(i => overlaps(d, addDays(d, 1), i)) ? "Reserved" : data?.blocked.some(i => overlaps(d, addDays(d, 1), i)) ? "Blocked" : "Available";
  const selectRange = (a: string, b: string) => { setStart(a < b ? a : b); setLast(a < b ? b : a); setError(null); };
  const pick = (d: string) => {
    if (dragged.current) { dragged.current = false; return; }
    if (anchor.current) { selectRange(anchor.current, d); anchor.current = null; }
    else { anchor.current = d; selectRange(d, d); }
  };
  const valid = !!data && !!start && !!last && start >= today && start >= month && last >= start && last < end;
  const conflict = valid && [...data.blocked, ...data.reserved].some(i => overlaps(start, addDays(last, 1), i));
  const changeAvailability = async (availabilityId?: string) => {
    if (submitting.current || !data || (!availabilityId && (!valid || conflict))) return;
    submitting.current = true; setBusy(true); setError(null);
    try {
      await mutate("/properties/availability", availabilityId ? { action: "UNBLOCK", property_id: propertyId, availability_id: availabilityId } : {
        action: "BLOCK", property_id: propertyId, start_date: start, end_date: addDays(last, 1), expected_version: data.availability_version,
      });
      setStart(""); setLast(""); anchor.current = null;
      toast.show({ title: availabilityId ? "Nights unblocked" : "Nights blocked", tone: "success" });
    } catch (cause) {
      const failure = cause as ApiError;
      if (failure.status === 409) toast.show({ title: failure.code === "DATES_UNAVAILABLE" ? "Dates no longer available" : "Availability has changed", description: "Review the refreshed calendar before trying again.", tone: "error" });
      else setError(failure);
    } finally {
      // Availability has no idempotency key: query after every outcome before permitting another write.
      propertyChanged(propertyId); submitting.current = false; setBusy(false);
    }
  };
  const days: (string | null)[] = Array(date(month).getUTCDay()).fill(null);
  for (let d = month; d < end; d = addDays(d, 1)) days.push(d);
  while (days.length % 7) days.push(null);

  return <section aria-labelledby="calendar-title" className="space-y-5">
    <div><h2 id="calendar-title" className="text-h2 font-semibold">Availability calendar</h2><p className="mt-1 max-w-prose text-small text-ink-2">Drag across nights or choose a first and last night. Then select Block nights to save. Reserved nights are managed under Reservations.</p></div>
    <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      <div className="min-w-0 rounded-xl border border-line bg-surface p-4 shadow-sm sm:p-6">
        <div className="mb-4 flex items-center justify-between gap-2"><Button variant="ghost" className="rounded-full !px-0 size-11" aria-label="Previous month" disabled={busy} onClick={() => changeMonth(-1)}><ChevronLeft className="size-5" aria-hidden="true" /></Button>
          <h3 className="text-h3 font-semibold" aria-live="polite">{date(month).toLocaleDateString("en-US", { month: "long", year: "numeric", timeZone: "UTC" })}</h3>
          <Button variant="ghost" className="rounded-full !px-0 size-11" aria-label="Next month" disabled={busy} onClick={() => changeMonth(1)}><ChevronRight className="size-5" aria-hidden="true" /></Button></div>
        {query.error ? <QueryError error={query.error} retry={query.reload} /> : !data ? <p role="status" className="py-12">Loading availability…</p> : <>
          <table aria-label="Nightly availability" className="w-full table-fixed border-collapse text-center text-small"><thead><tr>{["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map(d => <th key={d} scope="col" className="pb-3 text-caption font-medium text-ink-2">{d}</th>)}</tr></thead>
            <tbody>{Array.from({ length: days.length / 7 }, (_, row) => <tr key={row}>{days.slice(row * 7, row * 7 + 7).map((d, col) => {
              if (!d) return <td key={col} />;
              const status = stateFor(d);
              const selected = !!start && d >= start && d <= last;
              const disabled = busy || d < today || status !== "Available";
              return <td key={d} className="p-0.5 sm:p-1"><button type="button" disabled={disabled} aria-pressed={selected} aria-label={`${LONG.format(date(d))}, ${d < today ? "Past, " : ""}${status}${selected ? ", selected" : ""}`}
                className={cn("mx-auto flex aspect-square w-full max-w-16 select-none flex-col items-center justify-center gap-0.5 rounded-full text-body font-medium transition-colors duration-150", status === "Reserved" ? "bg-info-bg text-info" : status === "Blocked" ? "bg-surface-muted text-ink-2" : selected ? "bg-accent text-white" : "text-ink hover:bg-accent-soft", d < today && "font-normal text-ink-3 line-through", status === "Blocked" && "line-through", disabled && "cursor-not-allowed")}
                onPointerDown={e => { dragged.current = false; if (e.pointerType === "mouse" && e.button === 0) { drag.current = d; dragged.current = false; } }}
                onPointerEnter={e => { if (drag.current && e.buttons === 1 && drag.current !== d) { dragged.current = true; anchor.current = null; selectRange(drag.current, d); } }}
                onClick={e => { if (e.detail === 0) dragged.current = false; pick(d); }}>
                <span className="tabular-nums">{Number(d.slice(8))}</span>{status === "Reserved" ? <CalendarCheck className="size-3" aria-hidden="true" /> : status === "Blocked" ? <LockKeyhole className="size-3" aria-hidden="true" /> : <span className="h-3" aria-hidden="true" />}
              </button></td>;
            })}</tr>)}</tbody>
          </table>
          <div className="mt-4 flex flex-wrap gap-4 text-caption text-ink-2"><span className="flex items-center gap-1"><CalendarCheck className="size-4 text-info" aria-hidden="true" />Reserved</span><span className="flex items-center gap-1"><LockKeyhole className="size-4" aria-hidden="true" />Blocked by you</span><span>Blank nights are available</span></div>
        </>}
      </div>
      <div className="space-y-6">
        <form className="space-y-4 rounded-xl border border-line bg-surface p-6 shadow-md" onSubmit={e => { e.preventDefault(); void changeAvailability(); }}>
          <h3 className="text-h3 font-semibold">Block nights</h3>
          <p className="text-small text-ink-2">Select nights in the displayed month. The last night is included.</p>
          <TextField type="date" label="First night" required min={month > today ? month : today} max={addDays(end, -1)} value={start} disabled={busy || !data} onChange={e => { setStart(e.target.value); anchor.current = null; }} />
          <TextField type="date" label="Last night" required min={start || (month > today ? month : today)} max={addDays(end, -1)} value={last} disabled={busy || !data} onChange={e => { setLast(e.target.value); anchor.current = null; }} />
          <p role="status" className="text-small text-ink-2">{conflict ? "This selection includes reserved or blocked nights. Choose available nights." : valid ? `${shortDate(start)} – ${shortDate(last)} will be blocked.` : "Choose a valid first and last night in this month."}</p>
          <Button type="submit" loading={busy} disabled={!valid || conflict}>Block nights</Button>
        </form>
        {error && <div role="alert" className="space-y-1 text-small text-danger"><p>{error.message}</p><p>Check the refreshed calendar before trying again.</p>{error.traceId && <p className="break-all">Trace ID: {error.traceId}</p>}</div>}
        {data && <section className="rounded-xl border border-line bg-surface p-6 shadow-sm"><h3 className="font-semibold">Your blocks this month</h3>
          {data.blocked.length ? <ul className="mt-3 space-y-4">{data.blocked.map(block => <li key={block.availability_id} className="flex flex-wrap items-center justify-between gap-2 text-small">
            <span>{shortDate(block.start_date)} – {shortDate(addDays(block.end_date, -1))}</span><Button variant="secondary" disabled={busy} aria-label={`Unblock ${shortDate(block.start_date)} through ${shortDate(addDays(block.end_date, -1))}`} onClick={() => void changeAvailability(block.availability_id)}>Unblock entire period</Button>
          </li>)}</ul> : <p className="mt-2 text-small text-ink-2">You have no blocked nights this month.</p>}
        </section>}
      </div>
    </div>
  </section>;
}
