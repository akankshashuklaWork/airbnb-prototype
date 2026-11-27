/** Small, dependency-free scale helpers shared by the chart wrappers. */

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const full = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });

/** Axis tick text: in full under 10,000, compact above (one style per axis, decided by the axis maximum). */
export function tickFormatter(axisMax: number): (n: number) => string {
  return axisMax >= 10_000 ? (n) => compact.format(n) : (n) => full.format(n);
}

export const formatNumber = (n: number): string => full.format(n);

/** 0-based "nice" axis: a max and evenly spaced ticks at 1/2/5 x 10^k. */
export function niceTicks(dataMax: number, target = 4): number[] {
  if (!Number.isFinite(dataMax) || dataMax <= 0) return [0, 1];
  const rough = dataMax / target;
  const pow = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((m) => m * pow).find((s) => s >= rough) ?? 10 * pow;
  const ticks: number[] = [];
  for (let v = 0; v < dataMax + step; v += step) ticks.push(Number(v.toPrecision(12)));
  return ticks;
}

/** Path for a column: 4px rounded data-end (top), square at the baseline. */
export function columnPath(x: number, y: number, w: number, h: number, r = 4): string {
  if (h <= 0 || w <= 0) return "";
  const rr = Math.min(r, w / 2, h);
  return `M${x},${y + h}V${y + rr}Q${x},${y} ${x + rr},${y}H${x + w - rr}Q${x + w},${y} ${x + w},${y + rr}V${y + h}Z`;
}

/** Path for a horizontal bar: square at the left baseline, 4px rounded at the right data-end. */
export function barPath(x: number, y: number, w: number, h: number, r = 4): string {
  if (h <= 0 || w <= 0) return "";
  const rr = Math.min(r, h / 2, w);
  return `M${x},${y}H${x + w - rr}Q${x + w},${y} ${x + w},${y + rr}V${y + h - rr}Q${x + w},${y + h} ${x + w - rr},${y + h}H${x}Z`;
}
