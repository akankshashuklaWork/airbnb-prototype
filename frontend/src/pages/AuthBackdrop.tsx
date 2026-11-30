/**
 * Decorative backdrop for the sign-in and sign-up pages: a collage of the team's own illustrated tiles (generated SVG,
 * no downloaded or third-party artwork). Purely visual: hidden from assistive technology, no text for a screen reader.
 */
type Scene = "hills" | "coast" | "city" | "forest" | "dunes" | "lake";

interface Tile {
  scene: Scene;
  label: string;
  tall: boolean;
  colors: readonly [string, string, string, string]; // sky top, sky bottom, back shape, front shape
}

const COLUMNS: ReadonlyArray<{ offset: number; tiles: Tile[] }> = [
  { offset: -70, tiles: [
    { scene: "hills", label: "HOUSE", tall: false, colors: ["#fbcfe8", "#fde68a", "#86efac", "#15803d"] },
    { scene: "city", label: "LOFT", tall: true, colors: ["#c7d2fe", "#fbcfe8", "#6366f1", "#312e81"] },
  ] },
  { offset: 10, tiles: [
    { scene: "lake", label: "LAKE", tall: true, colors: ["#bae6fd", "#e0f2fe", "#64748b", "#0e7490"] },
    { scene: "forest", label: "CABIN", tall: false, colors: ["#fef08a", "#bbf7d0", "#16a34a", "#14532d"] },
  ] },
  { offset: -120, tiles: [
    { scene: "coast", label: "VILLA", tall: false, colors: ["#fed7aa", "#fef3c7", "#38bdf8", "#f59e0b"] },
    { scene: "dunes", label: "DESERT", tall: true, colors: ["#fecdd3", "#fed7aa", "#f97316", "#c2410c"] },
  ] },
  { offset: -20, tiles: [
    { scene: "city", label: "CONDO", tall: true, colors: ["#fde68a", "#fecaca", "#ef4444", "#7f1d1d"] },
    { scene: "hills", label: "FARM", tall: false, colors: ["#bae6fd", "#dcfce7", "#a3e635", "#4d7c0f"] },
  ] },
  { offset: -100, tiles: [
    { scene: "forest", label: "WOODS", tall: false, colors: ["#ddd6fe", "#e9d5ff", "#7c3aed", "#3b0764"] },
    { scene: "coast", label: "COAST", tall: true, colors: ["#99f6e4", "#fef9c3", "#0ea5e9", "#fbbf24"] },
  ] },
  { offset: 0, tiles: [
    { scene: "dunes", label: "RANCH", tall: true, colors: ["#fde68a", "#fed7aa", "#d97706", "#92400e"] },
    { scene: "lake", label: "RIVER", tall: false, colors: ["#a5f3fc", "#ecfccb", "#475569", "#0369a1"] },
  ] },
  { offset: -60, tiles: [
    { scene: "city", label: "TOWN", tall: false, colors: ["#bfdbfe", "#fde68a", "#0ea5e9", "#1e3a8a"] },
    { scene: "hills", label: "VALLEY", tall: true, colors: ["#fbcfe8", "#ddd6fe", "#a78bfa", "#6d28d9"] },
  ] },
];

function art(tile: Tile): string {
  const W = 300;
  const H = tile.tall ? 400 : 300;
  const [top, bottom, back, front] = tile.colors;
  const base = H - 20;
  let shapes = "";
  switch (tile.scene) {
    case "hills":
      shapes = `<circle cx="220" cy="${H * 0.42}" r="30" fill="#fff" opacity=".8"/>
<path d="M0 ${base - 70} Q90 ${base - 150} 190 ${base - 80} T300 ${base - 90} V${H} H0Z" fill="${back}"/>
<path d="M0 ${base - 20} Q120 ${base - 90} 300 ${base - 30} V${H} H0Z" fill="${front}"/>
<rect x="70" y="${base - 60}" width="50" height="34" fill="#fff"/><polygon points="62,${base - 60} 95,${base - 90} 128,${base - 60}" fill="#7c2d12"/>`;
      break;
    case "coast":
      shapes = `<circle cx="80" cy="${H * 0.42}" r="34" fill="#fff" opacity=".85"/>
<rect y="${base - 110}" width="300" height="140" fill="${back}"/>
<path d="M0 ${base - 70} Q40 ${base - 90} 80 ${base - 70} T160 ${base - 70} T240 ${base - 70} T320 ${base - 70}" stroke="#fff" stroke-width="4" fill="none" opacity=".7"/>
<path d="M0 ${base - 30} Q150 ${base - 80} 300 ${base - 20} V${H} H0Z" fill="${front}"/>
<rect x="228" y="${base - 90}" width="6" height="64" fill="#78350f"/><path d="M231 ${base - 90} q-34 -4 -40 22 M231 ${base - 90} q30 -10 42 14" stroke="#166534" stroke-width="8" fill="none"/>`;
      break;
    case "city": {
      const heights = [110, 170, 90, 200, 140, 120];
      shapes = heights
        .map((h, i) => {
          const x = 12 + i * 46;
          const windows = Array.from({ length: Math.floor(h / 32) }, (_, r) => `<rect x="${x + 8}" y="${base - h + 12 + r * 28}" width="8" height="10" fill="#fff" opacity=".7"/><rect x="${x + 24}" y="${base - h + 12 + r * 28}" width="8" height="10" fill="#fff" opacity=".7"/>`).join("");
          return `<rect x="${x}" y="${base - h}" width="40" height="${h + 20}" fill="${i % 2 ? front : back}"/>${windows}`;
        })
        .join("");
      break;
    }
    case "forest":
      shapes = `<circle cx="230" cy="${H * 0.4}" r="26" fill="#fff" opacity=".8"/>
${[30, 100, 170, 240].map((x, i) => `<polygon points="${x},${base - 20} ${x + 40},${base - 150 + i * 12} ${x + 80},${base - 20}" fill="${back}"/>`).join("")}
${[0, 70, 140, 210, 270].map((x, i) => `<polygon points="${x},${H} ${x + 36},${base - 90 + (i % 2) * 20} ${x + 72},${H}" fill="${front}"/>`).join("")}`;
      break;
    case "dunes":
      shapes = `<circle cx="150" cy="${H * 0.36}" r="38" fill="#fff" opacity=".8"/>
<path d="M0 ${base - 60} Q100 ${base - 140} 210 ${base - 70} T300 ${base - 80} V${H} H0Z" fill="${back}"/>
<path d="M0 ${base - 10} Q150 ${base - 90} 300 ${base - 20} V${H} H0Z" fill="${front}"/>`;
      break;
    case "lake":
      shapes = `<polygon points="0,${base - 40} 90,${base - 190} 190,${base - 40}" fill="${back}"/>
<polygon points="110,${base - 40} 210,${base - 150} 300,${base - 40}" fill="${back}" opacity=".75"/>
<rect y="${base - 40}" width="300" height="80" fill="${front}"/>
<path d="M20 ${base - 14} h70 M130 ${base + 4} h90" stroke="#fff" stroke-width="4" opacity=".6"/>`;
      break;
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${top}"/><stop offset="1" stop-color="${bottom}"/></linearGradient></defs>
<rect width="${W}" height="${H}" fill="url(#g)"/>${shapes}
<text x="150" y="${tile.tall ? 90 : 70}" text-anchor="middle" font-family="Arial Black, Arial, sans-serif" font-weight="900" font-size="46" fill="#111827" opacity=".82">${tile.label}</text>
</svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export function AuthBackdrop() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden bg-surface-muted">
      <div className="absolute left-1/2 top-0 flex -translate-x-1/2 gap-4">
        {COLUMNS.map((column, c) => (
          <div key={c} className="flex w-52 flex-none flex-col gap-4" style={{ marginTop: column.offset }}>
            {column.tiles.map((tile) => (
              <img key={tile.label} src={art(tile)} alt="" width={208} height={tile.tall ? 277 : 208} className="w-full rounded-xl shadow-md" />
            ))}
            {column.tiles.map((tile) => (
              <img key={`${tile.label}-2`} src={art({ ...tile, label: tile.label })} alt="" width={208} height={tile.tall ? 277 : 208} className="w-full rounded-xl shadow-md" />
            ))}
          </div>
        ))}
      </div>
      <div className="absolute inset-0 bg-black/30" />
    </div>
  );
}
