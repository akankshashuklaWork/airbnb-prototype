/**
 * Chart colours (US-51, REQ-UI-06). Validated with the six-check palette validator for colour-vision deficiency:
 * - SERIES: categorical, fixed order, never cycled. Worst adjacent CVD ΔE 11.0, normal-vision ΔE 28.3.
 *   Slot 1 is a stronger step of our teal accent (#0f766e itself reads grey as a chart fill - chroma below floor).
 *   Orange and amber are under 3:1 on white, so every chart ships a table view and value labels (the relief rule).
 * - STAGES: one-hue ordinal ramp for ordered steps (funnels), dark -> light; light end clears 2:1 on white.
 * Text never uses these colours: labels, values and legends use the ink tokens.
 */
export const SERIES = ["#0d9488", "#f47230", "#6a4ce2", "#f2a600", "#257de0"] as const;
export const STAGES = ["#0b3d39", "#115e59", "#0f766e", "#0d9488", "#14b8a6"] as const;

export const CHROME = {
  grid: "#e5e7eb", // hairline gridline (token --color-line)
  axis: "#9ca3af", // baseline
  ink2: "#4b5563", // axis text / legend (token --color-ink-2)
  surface: "#ffffff",
} as const;

/** Colour follows the series, not its rank: callers pass a stable index per entity. */
export function seriesColor(index: number): string {
  if (index < 0 || index >= SERIES.length) {
    throw new Error(`Charts support ${SERIES.length} series; fold the rest into "Other" (index ${index})`);
  }
  return SERIES[index];
}
