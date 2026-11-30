/**
 * Original, locally generated placeholder "photos" (ui-spec 12): a deterministic illustrated scene per seed (a landscape,
 * usually with a cottage, in one of several palettes).
 * No downloaded images, no licences, works offline. Replace with the team's own photos later if desired.
 */
function hash(seed: string): number {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

import { sceneArt, type Scene, type Tile } from "../ui/sceneArt";

const SCENES: Scene[] = ["hills", "coast", "forest", "dunes", "lake", "city"];
const COLORS: Tile["colors"][] = [
  ["#fbcfe8", "#fde68a", "#86efac", "#15803d"],
  ["#bae6fd", "#fef3c7", "#38bdf8", "#f59e0b"],
  ["#fef08a", "#bbf7d0", "#16a34a", "#14532d"],
  ["#fecdd3", "#fed7aa", "#f97316", "#c2410c"],
  ["#a5f3fc", "#ecfccb", "#64748b", "#0e7490"],
  ["#c7d2fe", "#fbcfe8", "#6366f1", "#312e81"],
  ["#ddd6fe", "#e9d5ff", "#7c3aed", "#3b0764"],
  ["#99f6e4", "#fef9c3", "#0ea5e9", "#fbbf24"],
];

/** The always-available drawing (no network, no file). Also the fallback when a real photo fails to load. */
export function illustrationPhoto(seed: string, variant = 0): string {
  const h = hash(`${seed}:${variant}`);
  return sceneArt({
    scene: SCENES[h % SCENES.length],
    label: "",
    tall: false,
    height: 225,
    house: true,
    colors: COLORS[(h >>> 4) % COLORS.length],
  });
}

/** Real and AI-made demo photos in public/stays (credits: public/stays/CREDITS.md), by property type. */
const STAY_PHOTOS: Record<string, { folder: string; count: number }> = {
  apartment: { folder: "apartment", count: 5 },
  condo: { folder: "apartment", count: 5 },
  house: { folder: "house", count: 4 },
  cabin: { folder: "cabin", count: 3 },
  loft: { folder: "loft", count: 2 },
};

/**
 * The picture for a stay that has none of its own. With a known property type it is one of the demo photos (the same
 * stay always gets the same one); otherwise, or for a type with no photos yet (e.g. villa), the illustration.
 */
export function generatedPhoto(seed: string, variant = 0, propertyType?: string): string {
  const pool = propertyType ? STAY_PHOTOS[propertyType.toLowerCase()] : undefined;
  if (!pool) return illustrationPhoto(seed, variant);
  const n = (hash(`${seed}:${variant}`) % pool.count) + 1;
  return `/stays/${pool.folder}-${n}.jpg`;
}

/** The demo photos in public/stays, offered in the host's listing form ("Choose a demo photo"). Credits: public/stays/CREDITS.md. */
export const DEMO_PHOTOS: ReadonlyArray<{ file: string; description: string }> = [
  { file: "apartment-1.jpg", description: "Apartment building with shops below, Santana Row, San José" },
  { file: "apartment-2.jpg", description: "Apartment building and street, Santana Row, San José" },
  { file: "apartment-3.jpg", description: "Apartment building exterior, Santana Row, San José" },
  { file: "apartment-4.jpg", description: "Apartment tower in the Potrero neighborhood, San Francisco" },
  { file: "apartment-5.jpg", description: "Apartment buildings over Yerba Buena Gardens, San Francisco" },
  { file: "house-1.jpg", description: "Historic mansion with a tower and a wide front lawn" },
  { file: "house-2.jpg", description: "Historic two-story building with a wooden balcony" },
  { file: "house-3.jpg", description: "Historic brick-and-wood house with a covered porch" },
  { file: "house-4.jpg", description: "Low historic adobe house with a front porch" },
  { file: "cabin-1.jpg", description: "Log cabin in a pine forest at golden hour" },
  { file: "cabin-2.jpg", description: "Lakeside log cabin with a wooden deck" },
  { file: "cabin-3.jpg", description: "Cabin living room with a stone fireplace" },
  { file: "loft-1.jpg", description: "Industrial loft with exposed brick and tall windows" },
  { file: "loft-2.jpg", description: "Loft bedroom with a large bed under a skylight" },
];
