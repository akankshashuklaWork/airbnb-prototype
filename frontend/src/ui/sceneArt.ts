/**
 * The team's own illustrated scene tiles (generated SVG data URIs; no downloaded or third-party artwork).
 * Used as decorative imagery on the sign-in backdrop and the home page destination row.
 */
export type Scene = "hills" | "coast" | "city" | "forest" | "dunes" | "lake";

export interface Tile {
  scene: Scene;
  label: string; // drawn on the tile; leave empty for none
  tall: boolean;
  /** Overrides the height (the width is always 300), e.g. 225 for a 4:3 photo. */
  height?: number;
  /** Draws a small cottage in the foreground. */
  house?: boolean;
  colors: readonly [string, string, string, string]; // sky top, sky bottom, back shape, front shape
}

export function sceneArt(tile: Tile): string {
  const W = 300;
  const H = tile.height ?? (tile.tall ? 400 : 300);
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
  if (tile.house && tile.scene !== "city") {
    const y = base - 48;
    shapes += `<rect x="105" y="${y}" width="92" height="56" fill="#fff" stroke="#7c2d12" stroke-width="3"/>
<polygon points="95,${y + 2} 151,${y - 36} 207,${y + 2}" fill="#7c2d12"/>
<rect x="141" y="${y + 24}" width="20" height="32" fill="#7c2d12"/>
<rect x="115" y="${y + 12}" width="18" height="16" fill="${top}" stroke="#7c2d12" stroke-width="2"/>
<rect x="169" y="${y + 12}" width="18" height="16" fill="${top}" stroke="#7c2d12" stroke-width="2"/>`;
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${top}"/><stop offset="1" stop-color="${bottom}"/></linearGradient></defs>
<rect width="${W}" height="${H}" fill="url(#g)"/>${shapes}
${tile.label ? `<text x="150" y="${tile.tall ? 90 : 70}" text-anchor="middle" font-family="Arial Black, Arial, sans-serif" font-weight="900" font-size="46" fill="#111827" opacity=".82">${tile.label}</text>` : ""}
</svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}
