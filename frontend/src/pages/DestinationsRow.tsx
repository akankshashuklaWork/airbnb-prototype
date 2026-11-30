import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { IconButton } from "../ui";
import { sceneArt, type Scene, type Tile } from "../ui/sceneArt";
import { EMPTY, toQuery } from "../search/params";

export interface Destination {
  city: string;
  state: string;
  count: number;
}

const SCENES: Scene[] = ["coast", "city", "hills", "forest", "dunes", "lake"];
const COLORS: Tile["colors"][] = [
  ["#bae6fd", "#fef3c7", "#38bdf8", "#f59e0b"],
  ["#c7d2fe", "#fbcfe8", "#6366f1", "#312e81"],
  ["#fbcfe8", "#fde68a", "#86efac", "#15803d"],
  ["#fef08a", "#bbf7d0", "#16a34a", "#14532d"],
  ["#fecdd3", "#fed7aa", "#f97316", "#c2410c"],
  ["#a5f3fc", "#ecfccb", "#475569", "#0369a1"],
];

/** Same city always gets the same picture. */
function pick(city: string): number {
  let h = 2166136261;
  for (let i = 0; i < city.length; i++) h = Math.imul(h ^ city.charCodeAt(i), 16777619);
  return (h >>> 0) % SCENES.length;
}

/**
 * A scrolling row of the cities that have stays, each with an illustrated tile. The cities and counts come from the
 * search service; the pictures are the team's own artwork. Choosing one runs a search for that city.
 */
export function DestinationsRow({ destinations }: { destinations: Destination[] }) {
  const list = useRef<HTMLUListElement>(null);
  const [edge, setEdge] = useState({ start: true, end: false });
  const shown = useMemo(() => [...destinations].sort((a, b) => b.count - a.count).slice(0, 12), [destinations]);

  const measure = () => {
    const el = list.current;
    if (el) setEdge({ start: el.scrollLeft <= 2, end: el.scrollLeft + el.clientWidth >= el.scrollWidth - 2 });
  };
  useEffect(measure, [shown]);

  const scroll = (direction: 1 | -1) => {
    const el = list.current;
    if (el) el.scrollBy({ left: direction * el.clientWidth * 0.8, behavior: "smooth" });
  };

  if (shown.length === 0) return null;
  return (
    <section aria-labelledby="destinations-heading" className="space-y-4">
      <div className="flex items-center justify-between gap-4">
        <h2 id="destinations-heading" className="text-h2 font-semibold">Popular destinations</h2>
        <div className="hidden gap-2 sm:flex">
          <IconButton label="Previous destinations" disabled={edge.start} onClick={() => scroll(-1)} className="size-9 border border-line"><ChevronLeft className="size-4" /></IconButton>
          <IconButton label="Next destinations" disabled={edge.end} onClick={() => scroll(1)} className="size-9 border border-line"><ChevronRight className="size-4" /></IconButton>
        </div>
      </div>
      <ul ref={list} onScroll={measure} className="-mx-1 flex snap-x gap-4 overflow-x-auto px-1 pb-1 [scrollbar-width:none]">
        {shown.map((d) => {
          const i = pick(d.city);
          return (
            <li key={`${d.city}-${d.state}`} className="w-36 flex-none snap-start sm:w-40 lg:w-44">
              <Link to={{ pathname: "/", search: `?${toQuery({ ...EMPTY, city: d.city })}` }} className="group block rounded-xl">
                <img
                  src={sceneArt({ scene: SCENES[i], label: "", tall: false, colors: COLORS[i] })}
                  alt=""
                  width={176}
                  height={176}
                  className="aspect-square w-full rounded-xl object-cover transition-transform duration-150 [@media(hover:hover)]:group-hover:scale-[1.02]"
                />
                <span className="mt-2 block text-body font-medium text-ink">{d.city}</span>
                <span className="block text-small text-ink-2">{d.count} {d.count === 1 ? "stay" : "stays"}{d.state ? ` · ${d.state}` : ""}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
