/**
 * Original, locally generated placeholder "photos" (ui-spec 12): a deterministic SVG per seed (palette + simple house).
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

const PALETTES: ReadonlyArray<readonly [string, string, string]> = [
  ["#fde68a", "#f59e0b", "#7c2d12"],
  ["#bae6fd", "#38bdf8", "#0c4a6e"],
  ["#bbf7d0", "#4ade80", "#14532d"],
  ["#fbcfe8", "#f472b6", "#831843"],
  ["#ddd6fe", "#a78bfa", "#3b0764"],
  ["#fed7aa", "#fb923c", "#7c2d12"],
  ["#99f6e4", "#2dd4bf", "#134e4a"],
];

export function generatedPhoto(seed: string, variant = 0): string {
  const h = hash(`${seed}:${variant}`);
  const [sky, ground, ink] = PALETTES[h % PALETTES.length];
  const roofY = 70 + (h % 20);
  const wide = 110 + ((h >> 3) % 50);
  const x = 200 - wide / 2;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" role="img">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${sky}"/><stop offset="1" stop-color="#ffffff"/></linearGradient></defs>
<rect width="400" height="300" fill="url(#g)"/>
<circle cx="${60 + (h % 280)}" cy="55" r="22" fill="#ffffff" opacity="0.75"/>
<rect y="215" width="400" height="85" fill="${ground}"/>
<rect x="${x}" y="${roofY + 40}" width="${wide}" height="${215 - roofY - 40}" fill="#ffffff" stroke="${ink}" stroke-width="3"/>
<polygon points="${x - 14},${roofY + 42} ${200},${roofY - 18} ${x + wide + 14},${roofY + 42}" fill="${ink}"/>
<rect x="${192}" y="${175}" width="26" height="40" fill="${ink}" opacity="0.85"/>
<rect x="${x + 14}" y="${roofY + 62}" width="28" height="28" fill="${sky}" stroke="${ink}" stroke-width="2"/>
<rect x="${x + wide - 42}" y="${roofY + 62}" width="28" height="28" fill="${sky}" stroke="${ink}" stroke-width="2"/>
</svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}
