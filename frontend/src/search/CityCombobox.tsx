import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { cn } from "../lib/cn";
import { fetchCities, type CitySuggestion } from "../lib/facets";

const SHOWN = 8;
const WAIT_MS = 200;

interface Props {
  label: string;
  value: string;
  onChange: (city: string) => void;
  /** The guest settled on a city (picked a suggestion, or pressed Enter on their own text). */
  onDone?: () => void;
  className?: string;
}

/** City field with suggestions, as an ARIA combobox: Down/Up move through the list, Enter picks, Esc closes the list
 *  (a second Esc is left to whatever holds the field). If the suggestions cannot be fetched it is just a text field. */
export function CityCombobox({ label, value, onChange, onDone, className }: Props) {
  const id = useId();
  const [options, setOptions] = useState<CitySuggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [typed, setTyped] = useState(false); // suggestions follow what the guest types, not a value that was only restored
  const skip = useRef(false);

  useEffect(() => {
    if (skip.current) { skip.current = false; return; }
    const ctl = new AbortController();
    const timer = setTimeout(() => {
      fetchCities(typed ? value : "", ctl.signal).then((c) => { setOptions(c.slice(0, SHOWN)); setActive(-1); }).catch(() => setOptions([]));
    }, WAIT_MS);
    return () => { clearTimeout(timer); ctl.abort(); };
  }, [value, typed]);

  const pick = (o: CitySuggestion) => {
    skip.current = true; // choosing is not typing: do not fetch again for the chosen name
    onChange(o.city);
    setOpen(false);
    setActive(-1);
    onDone?.();
  };
  const visible = open && options.length > 0;
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (options.length === 0) return;
      e.preventDefault();
      setOpen(true);
      setActive((a) => (e.key === "ArrowDown" ? (a + 1) % options.length : (a - 1 + options.length) % options.length));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (visible && active >= 0) pick(options[active]);
      else (setOpen(false), onDone?.());
    } else if (e.key === "Escape" && visible) {
      e.stopPropagation(); // the first Esc closes the list only
      setOpen(false);
    }
  };

  return (
    <div className={cn("relative", className)}>
      <input
        role="combobox" aria-label={label} aria-expanded={visible} aria-controls={`${id}-list`} aria-autocomplete="list"
        aria-activedescendant={visible && active >= 0 ? `${id}-${active}` : undefined} autoComplete="off" maxLength={80}
        placeholder="City" value={value} onChange={(e) => { setTyped(true); setOpen(true); onChange(e.target.value); }}
        onFocus={() => setOpen(true)} onKeyDown={onKey}
        className="min-h-11 w-full rounded-md border border-line-input bg-surface px-3 text-body text-ink placeholder:text-ink-3"
      />
      <ul id={`${id}-list`} role="listbox" aria-label={`${label} suggestions`} hidden={!visible}
        className="absolute left-0 right-0 top-full z-50 mt-1 max-h-72 overflow-auto rounded-md border border-line bg-surface p-1 shadow-lg">
        {options.map((o, i) => (
          <li key={`${o.city}-${o.state}`} id={`${id}-${i}`} role="option" aria-selected={i === active}
            onMouseDown={(e) => (e.preventDefault(), pick(o))}
            className={cn("flex min-h-11 cursor-pointer items-center justify-between gap-3 rounded px-3 text-small", i === active ? "bg-accent-soft" : "hover:bg-surface-muted")}>
            <span>{o.city}, {o.state}</span>
            <span className="text-caption text-ink-3">{o.count} {o.count === 1 ? "place" : "places"}</span>
          </li>
        ))}
      </ul>
      <p role="status" className="sr-only">{visible ? `${options.length} suggestion${options.length === 1 ? "" : "s"}` : ""}</p>
    </div>
  );
}
