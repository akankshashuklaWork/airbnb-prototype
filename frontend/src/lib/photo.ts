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

export function generatedPhoto(seed: string, variant = 0): string {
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
