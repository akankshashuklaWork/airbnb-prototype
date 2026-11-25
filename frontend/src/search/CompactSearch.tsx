import { Search as SearchIcon, X } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { Button, IconButton, TextField } from "../ui";
import { CityCombobox } from "./CityCombobox";
import { MAX_GUESTS, summary, today, validate, type Search } from "./params";

/** Small screens: one rounded pill ("Where to? · Dates · Guests") that opens a full-screen sheet with the same fields
 *  stacked and a Search button that stays in view (ui-spec 9). Focus stays inside the sheet; Esc closes it. */
export function CompactSearch({ value, onSearch }: { value: Search; onSearch: (s: Search) => void }) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(value);
  const [error, setError] = useState<string | null>(null);
  const pill = useRef<HTMLButtonElement>(null);
  const sheet = useRef<HTMLDivElement>(null);
  const s = summary(value);
  const dates = value.checkIn && value.checkOut ? `${s.checkIn} – ${s.checkOut}` : "Any dates";

  useEffect(() => setDraft(value), [value]);
  useEffect(() => {
    if (open) sheet.current?.querySelector<HTMLElement>("input")?.focus();
  }, [open]);

  const close = () => (setOpen(false), setError(null), pill.current?.focus());
  const trap = (e: KeyboardEvent) => {
    if (e.key === "Escape") return close();
    if (e.key !== "Tab") return;
    const items = [...sheet.current!.querySelectorAll<HTMLElement>("input, button:not(:disabled)")];
    const [first, last] = [items[0], items[items.length - 1]];
    if (e.shiftKey && document.activeElement === first) (e.preventDefault(), last.focus());
    else if (!e.shiftKey && document.activeElement === last) (e.preventDefault(), first.focus());
  };
  const submit = () => {
    const problem = validate(draft);
    setError(problem);
    if (!problem) {
      setOpen(false);
      onSearch({ ...draft, city: draft.city.trim() });
    }
  };

  return (
    <>
      <button ref={pill} type="button" aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(true)}
        className="flex min-h-11 w-full items-center gap-2 rounded-full border border-line-input bg-surface px-4 text-left shadow-sm">
        <SearchIcon className="size-4 shrink-0 text-ink-2" aria-hidden="true" />
        <span className="truncate text-small text-ink">
          {value.city.trim() ? s.where : "Where to?"} · {dates} · {value.guests ? s.guests : "Guests"}
        </span>
      </button>
      {open && createPortal(
        <div ref={sheet} role="dialog" aria-modal="true" aria-label="Search stays" onKeyDown={trap}
          className="fixed inset-0 z-50 flex flex-col bg-surface">
          <div className="flex items-center justify-between border-b border-line px-4 py-2">
            <h2 className="text-h3 font-semibold">Search stays</h2>
            <IconButton label="Close search" onClick={close}><X className="size-5" /></IconButton>
          </div>
          <form onSubmit={(e) => (e.preventDefault(), submit())} className="flex flex-1 flex-col">
            <div className="flex flex-1 flex-col gap-4 overflow-y-auto p-4">
              <div className="flex flex-col gap-1.5">
                <span className="text-small font-medium text-ink">Where</span>
                <CityCombobox label="Where" value={draft.city} onChange={(city) => setDraft({ ...draft, city })} />
              </div>
              <TextField label="Check-in" type="date" min={today()} value={draft.checkIn}
                onChange={(e) => setDraft({ ...draft, checkIn: e.target.value, checkOut: draft.checkOut > e.target.value ? draft.checkOut : "" })} />
              <TextField label="Check-out" type="date" min={draft.checkIn || today()} value={draft.checkOut}
                onChange={(e) => setDraft({ ...draft, checkOut: e.target.value })} />
              <TextField label="Guests" type="number" inputMode="numeric" min={1} max={MAX_GUESTS} value={draft.guests || ""}
                placeholder="Add guests" onChange={(e) => setDraft({ ...draft, guests: Number(e.target.value) })} />
              {error && <p role="alert" className="rounded-md bg-danger-bg px-3 py-2 text-small text-danger">{error}</p>}
            </div>
            <div className="sticky bottom-0 border-t border-line bg-surface p-4">
              <Button type="submit" size="lg" className="w-full">Search</Button>
            </div>
          </form>
        </div>,
        document.body, // not inside the header: its blur makes position:fixed relative to the header, not the screen
      )}
    </>
  );
}
