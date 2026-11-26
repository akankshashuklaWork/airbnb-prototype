import { useState } from "react";
import { ChartCard, ChartTooltip, type ChartState } from "./ChartCard";
import { seriesColor } from "./palette";
import { formatNumber } from "./scale";

export interface Part {
  name: string;
  value: number;
  colorIndex?: number;
}

const HEIGHT = 28; // a tall segmented bar never grows past 28px
const GAP = 2; // surface gap between parts
const INK = "#111827";

/** White or near-black, whichever reads better on the fill (WCAG relative luminance). */
export function labelInk(hex: string): string {
  const lum = (h: string) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const L = lum(hex);
  const onWhite = 1.05 / (L + 0.05);
  const onInk = (L + 0.05) / (lum(INK) + 0.05);
  return onWhite >= onInk ? "#ffffff" : INK;
}

/** One whole split into parts (instead of a donut): widths are shares, each part's share printed inside when it fits. */
export function SegmentedBar({ parts, width, label, valueFormat = formatNumber }: { parts: Part[]; width: number; label: string; valueFormat?: (n: number) => string }) {
  const [active, setActive] = useState<number | null>(null);
  const shown = parts.filter((p) => p.value > 0); // a part at zero draws nothing
  const total = shown.reduce((sum, p) => sum + p.value, 0);
  const usable = width - GAP * Math.max(shown.length - 1, 0);
  let cursor = 0;
  const blocks = shown.map((p) => {
    const w = total > 0 ? (p.value / total) * usable : 0;
    const block = { ...p, x: cursor, w, share: total > 0 ? Math.round((p.value / total) * 100) : 0, color: seriesColor(p.colorIndex ?? parts.indexOf(p)) };
    cursor += w + GAP;
    return block;
  });
  return (
    <div className="relative">
      <svg width={width} height={HEIGHT} role="group" aria-label={label} className="block overflow-visible">
        {blocks.map((b, i) => {
          const text = `${b.share}%`;
          const fits = b.w >= text.length * 7.5 + 12; // ~7.5px per character at 12px, plus padding
          return (
            <g
              key={b.name}
              tabIndex={0}
              role="img"
              aria-label={`${b.name}: ${valueFormat(b.value)}, ${b.share}%`}
              onPointerEnter={() => setActive(i)}
              onPointerLeave={() => setActive(null)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
              className="outline-none [&:focus-visible>rect]:stroke-focus"
            >
              <rect x={b.x} y={0} width={b.w} height={HEIGHT} rx={4} fill={b.color} strokeWidth={2} />
              {fits && (
                <text x={b.x + 6} y={HEIGHT / 2} dy="0.35em" fontSize={12} fontWeight={600} fill={labelInk(b.color)} className="tabular-nums">
                  {text}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      {active !== null && (
        <ChartTooltip
          x={blocks[active].x + blocks[active].w / 2}
          y={0}
          title={blocks[active].name}
          rows={[{ name: `${blocks[active].share}%`, value: valueFormat(blocks[active].value), color: blocks[active].color }]}
        />
      )}
    </div>
  );
}

export function SegmentedBarCard({ title, description, parts, valueFormat = formatNumber, partLabel = "Part", state, emptyText, error }: {
  title: string;
  description?: string;
  parts: Part[];
  valueFormat?: (n: number) => string;
  partLabel?: string;
  state?: ChartState;
  emptyText?: string;
  error?: { message: string; traceId?: string; onRetry?: () => void };
}) {
  const total = parts.reduce((sum, p) => sum + Math.max(p.value, 0), 0);
  return (
    <ChartCard
      title={title}
      description={description}
      state={state ?? (total === 0 ? "empty" : "ready")}
      emptyText={emptyText}
      error={error}
      legend={parts.map((p, i) => ({ name: p.name, color: seriesColor(p.colorIndex ?? i) }))}
      table={{
        columns: [partLabel, "Count", "Share"],
        rows: parts.map((p) => [p.name, valueFormat(p.value), `${total > 0 ? Math.round((p.value / total) * 100) : 0}%`]),
      }}
    >
      {(width) => <SegmentedBar label={title} parts={parts} width={width} valueFormat={valueFormat} />}
    </ChartCard>
  );
}
