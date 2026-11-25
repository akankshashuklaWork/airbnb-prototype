import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { cn } from "../lib/cn";

const DAY_MS = 86_400_000;
const parse = (iso: string) => new Date(`${iso}T00:00:00Z`);
const fmt = (d: Date) => d.toISOString().slice(0, 10);
const add = (iso: string, days: number) => fmt(new Date(parse(iso).getTime() + days * DAY_MS));
const nights = (a: string, b: string) => Math.round((parse(b).getTime() - parse(a).getTime()) / DAY_MS);
const addMonths = (iso: string, n: number) => {
  const d = parse(iso);
  const last = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + n + 1, 0)).getUTCDate(); // 31 Jan + 1 month = 28/29 Feb
  return fmt(new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + n, Math.min(d.getUTCDate(), last))));
};
const LONG = new Intl.DateTimeFormat("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
const MONTH = new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric", timeZone: "UTC" });
const SHORT = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const WEEK = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];

interface Props {
  start: string;
  end: string;
  /** First date that can be chosen (yyyy-mm-dd). */
  min: string;
  maxNights?: number;
  onChange: (start: string, end: string) => void;
}

/** A month calendar for choosing check-in and check-out. First pick sets the start, a later date sets the end (an earlier
 *  one starts again). Arrow keys move by a day or a week, Home/End to the week's ends, Page Up/Down by a month (with Shift,
 *  a year), Enter or Space picks. Dates that cannot be chosen are disabled, with the reason in their name. */
export function DateRangePicker({ start, end, min, maxNights = 30, onChange }: Props) {
  const [focus, setFocus] = useState(start || min);
  const grid = useRef<HTMLTableElement>(null);
  const moved = useRef(false); // only take focus after the user has moved, not on first render

  useEffect(() => {
    if (moved.current) grid.current?.querySelector<HTMLElement>('button[tabindex="0"]')?.focus();
  }, [focus]);

  const picking = start !== "" && end === "";
  const reason = (d: string): string | null => {
    if (d < min) return "in the past";
    if (picking && d > start && nights(start, d) > maxNights) return `more than ${maxNights} nights`;
    return null;
  };
  const pick = (d: string) => {
    if (reason(d)) return;
    if (picking && d > start) onChange(start, d);
    else onChange(d, "");
  };
  const go = (d: string) => {
    moved.current = true;
    setFocus(d < min ? min : d);
  };
  const onKey = (e: KeyboardEvent<HTMLTableElement>) => {
    const step: Record<string, string> = {
      ArrowLeft: add(focus, -1), ArrowRight: add(focus, 1), ArrowUp: add(focus, -7), ArrowDown: add(focus, 7),
      Home: add(focus, -parse(focus).getUTCDay()), End: add(focus, 6 - parse(focus).getUTCDay()),
      PageUp: addMonths(focus, e.shiftKey ? -12 : -1), PageDown: addMonths(focus, e.shiftKey ? 12 : 1),
    };
    if (step[e.key]) (e.preventDefault(), go(step[e.key]));
  };

  const first = parse(`${focus.slice(0, 8)}01`);
  const cells: (string | null)[] = Array(first.getUTCDay()).fill(null);
  for (let d = new Date(first); d.getUTCMonth() === first.getUTCMonth(); d.setUTCDate(d.getUTCDate() + 1)) cells.push(fmt(d));
  while (cells.length % 7) cells.push(null);
  const weeks = Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7));

  return (
    <div className="w-72">
      <div className="mb-2 flex items-center justify-between">
        <button type="button" aria-label="Previous month" onClick={() => go(addMonths(focus, -1))}
          className="inline-flex size-11 items-center justify-center rounded-full hover:bg-surface-muted"><ChevronLeft className="size-5" aria-hidden="true" /></button>
        <h3 aria-live="polite" className="text-body font-semibold">{MONTH.format(parse(focus))}</h3>
        <button type="button" aria-label="Next month" onClick={() => go(addMonths(focus, 1))}
          className="inline-flex size-11 items-center justify-center rounded-full hover:bg-surface-muted"><ChevronRight className="size-5" aria-hidden="true" /></button>
      </div>
      <table ref={grid} role="grid" aria-label={MONTH.format(parse(focus))} onKeyDown={onKey} className="w-full border-separate border-spacing-y-1 text-center text-small">
        <thead><tr>{WEEK.map((w) => <th key={w} scope="col" className="text-caption font-medium text-ink-3">{w}</th>)}</tr></thead>
        <tbody>
          {weeks.map((week, i) => (
            <tr key={i}>
              {week.map((d, j) => {
                if (!d) return <td key={j} />;
                const off = reason(d);
                const isEdge = d === start || d === end;
                const inside = start !== "" && end !== "" && d > start && d < end;
                const current = d === focus;
                return (
                  <td key={d} className={cn(inside && "bg-accent-soft", d === start && end && "rounded-l-full bg-accent-soft", d === end && "rounded-r-full bg-accent-soft")}>
                    <button type="button" tabIndex={current ? 0 : -1} disabled={!!off} aria-pressed={isEdge} onClick={() => pick(d)}
                      aria-label={`${LONG.format(parse(d))}${d === start ? ", check-in" : d === end ? ", check-out" : inside ? ", in your stay" : ""}${off ? `, unavailable: ${off}` : ""}`}
                      className={cn("inline-flex size-10 items-center justify-center rounded-full", isEdge ? "bg-accent text-white" : "hover:bg-surface-muted", off && "cursor-not-allowed text-ink-3 line-through opacity-60")}>
                      {Number(d.slice(8))}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p role="status" className="mt-2 min-h-5 text-small text-ink-2">
        {start && end ? `${SHORT.format(parse(start))} to ${SHORT.format(parse(end))}, ${nights(start, end)} night${nights(start, end) === 1 ? "" : "s"}`
          : start ? `Check-in ${SHORT.format(parse(start))}. Now choose check-out.` : "Choose your check-in date."}
      </p>
    </div>
  );
}
