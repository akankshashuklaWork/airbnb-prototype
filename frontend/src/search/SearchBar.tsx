import { Minus, Plus, Search as SearchIcon } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { cn } from "../lib/cn";
import { DateRangePicker } from "../ui";
import { MAX_GUESTS, MAX_NIGHTS, summary, today, validate, type Search } from "./params";

type Part = "where" | "in" | "out" | "guests";
const NEXT: Record<Part, Part | null> = { where: "in", in: "out", out: "guests", guests: null };
const INPUT = "min-h-11 w-full rounded-md border border-line-input bg-surface px-3 text-body text-ink";

/** Desktop segmented search: Where, Check-in, Check-out, Guests, Search (ui-spec 9). Each part opens a small panel under
 *  it. Tab moves between the parts, Enter on a field moves to the next one, Esc closes the panel and gives focus back. */
export function SearchBar({ value, onSearch }: { value: Search; onSearch: (s: Search) => void }) {
  const [draft, setDraft] = useState(value);
  const [open, setOpen] = useState<Part | null>(null);
  const [error, setError] = useState<string | null>(null);
  const root = useRef<HTMLFormElement>(null);
  const buttons = useRef<Record<string, HTMLButtonElement | null>>({});
  const panel = useRef<HTMLDivElement>(null);
  const s = summary(draft);

  useEffect(() => setDraft(value), [value]); // the address changed (back button, new search elsewhere)
  useEffect(() => {
    const p = panel.current;
    (p?.querySelector<HTMLElement>('[tabindex="0"]') ?? p?.querySelector<HTMLElement>("input, button"))?.focus();
  }, [open]);
  useEffect(() => {
    const away = (e: MouseEvent) => !root.current?.contains(e.target as Node) && setOpen(null);
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, []);

  const close = (back = true) => {
    const was = open;
    setOpen(null);
    if (back && was) buttons.current[was]?.focus();
  };
  const onKey = (e: KeyboardEvent) => e.key === "Escape" && open && (e.stopPropagation(), close());
  const advance = (from: Part) => (NEXT[from] ? setOpen(NEXT[from]) : close());
  const submit = () => {
    const problem = validate(draft);
    setError(problem);
    if (!problem) {
      setOpen(null);
      onSearch({ ...draft, city: draft.city.trim() });
    }
  };

  const segment = (part: Part, name: string, text: string, filled: boolean) => (
    <button
      type="button"
      ref={(el) => void (buttons.current[part] = el)}
      aria-label={`${name}: ${text}`}
      aria-haspopup="dialog"
      aria-expanded={open === part}
      aria-controls={open === part ? `search-${part === "in" || part === "out" ? "dates" : part}` : undefined}
      onClick={() => setOpen(open === part ? null : part)}
      className={cn(
        "flex min-h-12 flex-col justify-center rounded-full px-3 text-left hover:bg-surface-muted xl:px-4",
        open === part && "bg-surface-muted",
      )}
    >
      <span className="text-caption font-semibold text-ink">{name}</span>
      <span className={cn("max-w-24 truncate text-small xl:max-w-32", filled ? "text-ink" : "text-ink-3")}>{text}</span>
    </button>
  );
  const dialog = (part: Part, name: string, body: React.ReactNode) =>
    open === part && (
      <div id={`search-${part}`} ref={panel} role="dialog" aria-label={name}
        className="absolute left-0 top-full z-50 mt-2 w-72 rounded-xl border border-line bg-surface p-4 shadow-lg">
        {body}
      </div>
    );

  return (
    <form ref={root} role="search" aria-label="Search stays" onKeyDown={onKey} onSubmit={(e) => (e.preventDefault(), submit())}
      className="relative">
      <div className="flex items-center rounded-full border border-line-input bg-surface py-1 pl-2 pr-1 shadow-sm">
        {segment("where", "Where", s.where, !!draft.city.trim())}
        <span className="h-6 w-px bg-line" aria-hidden="true" />
        {segment("in", "Check-in", s.checkIn, !!draft.checkIn)}
        <span className="h-6 w-px bg-line" aria-hidden="true" />
        {segment("out", "Check-out", s.checkOut, !!draft.checkOut)}
        <span className="h-6 w-px bg-line" aria-hidden="true" />
        {segment("guests", "Guests", s.guests, !!draft.guests)}
        <button type="submit" aria-label="Search"
          className="ml-1 inline-flex size-11 items-center justify-center rounded-full bg-accent text-white hover:bg-accent-hover">
          <SearchIcon className="size-5" aria-hidden="true" />
        </button>
      </div>
      {dialog("where", "Where", (
        <input aria-label="Where" className={INPUT} placeholder="City" maxLength={80} value={draft.city}
          onChange={(e) => setDraft({ ...draft, city: e.target.value })}
          onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), advance("where"))} />
      ))}
      {(open === "in" || open === "out") && (
        <div id="search-dates" ref={panel} role="dialog" aria-label="Dates"
          className="absolute left-0 top-full z-50 mt-2 rounded-xl border border-line bg-surface p-4 shadow-lg">
          <DateRangePicker start={draft.checkIn} end={draft.checkOut} min={today()} maxNights={MAX_NIGHTS}
            onChange={(checkIn, checkOut) => (setDraft({ ...draft, checkIn, checkOut }), setOpen(checkOut ? "guests" : "out"))} />
        </div>
      )}
      {dialog("guests", "Guests", (
        <div role="group" aria-label="Number of guests" className="flex items-center justify-between">
          <span className="text-body text-ink">Guests</span>
          <span className="flex items-center gap-3">
            <button type="button" aria-label="Fewer guests" disabled={draft.guests <= 1}
              onClick={() => setDraft({ ...draft, guests: draft.guests - 1 })}
              className="inline-flex size-11 items-center justify-center rounded-full border border-line-input disabled:opacity-40">
              <Minus className="size-4" aria-hidden="true" />
            </button>
            <output aria-live="polite" className="w-6 text-center text-body font-medium">{draft.guests || 1}</output>
            <button type="button" aria-label="More guests" disabled={draft.guests >= MAX_GUESTS}
              onClick={() => setDraft({ ...draft, guests: (draft.guests || 1) + 1 })}
              className="inline-flex size-11 items-center justify-center rounded-full border border-line-input disabled:opacity-40">
              <Plus className="size-4" aria-hidden="true" />
            </button>
          </span>
        </div>
      ))}
      {error && <p role="alert" className="absolute left-0 top-full mt-2 rounded-md bg-danger-bg px-3 py-1.5 text-small text-danger">{error}</p>}
    </form>
  );
}
