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

/** Real photos (Wikimedia Commons, credited in public/destinations/CREDITS.md). Cities not listed keep an illustrated tile. */
const PHOTOS: Record<string, { file: string; credit: string }> = {
  "san jose": { file: "san-jose.jpg", credit: "San Jose: Michael from San Jose, CC BY 2.0" },
  "mountain view": { file: "mountain-view.jpg", credit: "Mountain View: Pi.1415926535, CC BY-SA 3.0" },
  "san francisco": { file: "san-francisco.jpg", credit: "San Francisco: Frank Schulenburg, CC BY-SA 4.0" },
  "santa cruz": { file: "santa-cruz.jpg", credit: "Santa Cruz: The wub, CC BY-SA 4.0" },
};

/** Generic scenic views for cities without their own photo. Not photos of the named town (the credit line says so). */
const SCENIC: ReadonlyArray<{ file: string; credit: string }> = [
  { file: "scenic-1.jpg", credit: "Tuxyso, CC BY-SA 3.0" },
  { file: "scenic-2.jpg", credit: "DimiTalen, CC BY-SA 3.0" },
  { file: "scenic-3.jpg", credit: "Frank Schulenburg, CC BY-SA 3.0" },
  { file: "scenic-4.jpg", credit: "King of Hearts, CC BY-SA 3.0" },
  { file: "scenic-5.jpg", credit: "Dietmar Rabich, CC BY-SA 4.0" },
  { file: "scenic-6.jpg", credit: "Rhododendrites, CC BY-SA 4.0" },
  { file: "scenic-7.jpg", credit: "DimiTalen, CC BY-SA 3.0" },
  { file: "scenic-8.jpg", credit: "Tuxyso, CC BY-SA 3.0" },
];

/** Same city always gets the same picture. */
function hash(city: string): number {
  let h = 2166136261;
  for (let i = 0; i < city.length; i++) h = Math.imul(h ^ city.charCodeAt(i), 16777619);
  return h >>> 0;
}
const pick = (city: string) => hash(city) % SCENES.length;
const scenicFor = (city: string) => SCENIC[hash(city) % SCENIC.length];

/**
 * A scrolling row of the cities that have stays, each with an illustrated tile. The cities and counts come from the
 * search service; the pictures are the team's own artwork. Choosing one runs a search for that city.
 */
export function DestinationsRow({ destinations }: { destinations: Destination[] }) {
  const list = useRef<HTMLUListElement>(null);
  const [edge, setEdge] = useState({ start: true, end: false });
  const shown = useMemo(() => [...destinations].sort((a, b) => Number(!!PHOTOS[b.city.toLowerCase()]) - Number(!!PHOTOS[a.city.toLowerCase()]) || b.count - a.count).slice(0, 12), [destinations]);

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
  const named = shown.flatMap((d) => PHOTOS[d.city.toLowerCase()]?.credit ?? []);
  const scenic = [...new Set(shown.filter((d) => !PHOTOS[d.city.toLowerCase()]).map((d) => scenicFor(d.city).credit))];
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
          const photo = PHOTOS[d.city.toLowerCase()] ?? scenicFor(d.city);
          return (
            <li key={`${d.city}-${d.state}`} className="w-36 flex-none snap-start sm:w-40 lg:w-44">
              <Link to={{ pathname: "/", search: `?${toQuery({ ...EMPTY, city: d.city })}` }} className="group block rounded-xl">
                <img
                  src={`/destinations/${photo.file}`}
                  onError={(event) => {
                    if (!event.currentTarget.src.startsWith("data:")) event.currentTarget.src = sceneArt({ scene: SCENES[i], label: "", tall: false, colors: COLORS[i] });
                  }}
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
      <p className="text-caption text-ink-2">
        Photos from Wikimedia Commons. {named.length > 0 && <>{named.join(" · ")}. </>}
        {scenic.length > 0 && <>Other tiles show scenic views, not the named town: {scenic.join(" · ")}.</>}
      </p>
    </section>
  );
}
