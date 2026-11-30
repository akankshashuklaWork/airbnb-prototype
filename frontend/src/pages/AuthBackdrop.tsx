import { sceneArt, type Tile } from "../ui/sceneArt";

/**
 * Decorative backdrop for the sign-in and sign-up pages: a collage of the team's own illustrated tiles (generated SVG,
 * no downloaded or third-party artwork). Purely visual: hidden from assistive technology, no text for a screen reader.
 */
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

export function AuthBackdrop() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden bg-surface-muted">
      <div className="absolute left-1/2 top-0 flex -translate-x-1/2 gap-4">
        {COLUMNS.map((column, c) => (
          <div key={c} className="flex w-52 flex-none flex-col gap-4" style={{ marginTop: column.offset }}>
            {column.tiles.map((tile) => (
              <img key={tile.label} src={sceneArt(tile)} alt="" width={208} height={tile.tall ? 277 : 208} className="w-full rounded-xl shadow-md" />
            ))}
            {column.tiles.map((tile) => (
              <img key={`${tile.label}-2`} src={sceneArt({ ...tile, label: tile.label })} alt="" width={208} height={tile.tall ? 277 : 208} className="w-full rounded-xl shadow-md" />
            ))}
          </div>
        ))}
      </div>
      <div className="absolute inset-0 bg-black/30" />
    </div>
  );
}
