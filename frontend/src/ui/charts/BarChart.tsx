import { useState } from "react";
import { ChartCard, ChartTooltip, type ChartState } from "./ChartCard";
import { CHROME, seriesColor } from "./palette";
import { columnPath, formatNumber, niceTicks, tickFormatter } from "./scale";

export interface BarSeries {
  name: string;
  values: number[];
  /** Stable colour slot for this entity, so filtering never repaints the survivors. Defaults to its position. */
  colorIndex?: number;
}

interface BarChartProps {
  categories: string[];
  series: BarSeries[];
  width: number;
  height?: number;
  valueFormat?: (n: number) => string;
  label: string;
}

const M = { top: 20, right: 8, bottom: 28, left: 44 };
const MAX_BAR = 24; // never fill the slot: let the band's leftover be air
const GAP = 2; // surface gap between touching bars

/** Columns from one baseline: thin bars, 4px rounded tops, hairline grid, tooltip on hover and keyboard focus. */
export function BarChart({ categories, series, width, height = 220, valueFormat = formatNumber, label }: BarChartProps) {
  const [active, setActive] = useState<number | null>(null);
  const plotW = Math.max(width - M.left - M.right, 40);
  const plotH = height - M.top - M.bottom;
  const max = Math.max(0, ...series.flatMap((s) => s.values));
  const ticks = niceTicks(max);
  const top = ticks[ticks.length - 1];
  const fmtTick = tickFormatter(top);
  const band = plotW / Math.max(categories.length, 1);
  const barW = Math.max(2, Math.min(MAX_BAR, (band * 0.7 - GAP * (series.length - 1)) / series.length));
  const groupW = barW * series.length + GAP * (series.length - 1);
  const y = (v: number) => M.top + plotH - (v / top) * plotH;
  const labelEvery = Math.max(1, Math.ceil(categories.length / Math.max(1, Math.floor(plotW / 56))));
  const capLabels = series.length === 1 && categories.length <= 8;
  const colors = series.map((s, i) => seriesColor(s.colorIndex ?? i));

  return (
    <div className="relative" onPointerLeave={() => setActive(null)}>
      <svg width={width} height={height} role="group" aria-label={label} className="block overflow-visible">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={M.left} x2={M.left + plotW} y1={y(t)} y2={y(t)} stroke={t === 0 ? CHROME.axis : CHROME.grid} strokeWidth={1} />
            <text x={M.left - 8} y={y(t)} dy="0.32em" textAnchor="end" fontSize={12} fill={CHROME.ink2} className="tabular-nums">
              {fmtTick(t)}
            </text>
          </g>
        ))}
        {categories.map((cat, c) => {
          const x0 = M.left + c * band + (band - groupW) / 2;
          const summary = series.map((s) => `${s.name} ${valueFormat(s.values[c] ?? 0)}`).join(", ");
          return (
            <g
              key={cat}
              tabIndex={0}
              role="img"
              aria-label={`${cat}: ${summary}`}
              onPointerEnter={() => setActive(c)}
              onFocus={() => setActive(c)}
              onBlur={() => setActive(null)}
              opacity={active === null || active === c ? 1 : 0.55}
              className="outline-none [&:focus-visible>.hit]:stroke-focus"
            >
              <rect className="hit" x={M.left + c * band} y={M.top} width={band} height={plotH} fill="transparent" strokeWidth={2} />
              {series.map((s, i) => {
                const v = s.values[c] ?? 0;
                return <path key={s.name} d={columnPath(x0 + i * (barW + GAP), y(v), barW, y(0) - y(v))} fill={colors[i]} />;
              })}
              {capLabels && (
                <text x={x0 + barW / 2} y={y(series[0].values[c] ?? 0) - 6} textAnchor="middle" fontSize={12} fill={CHROME.ink2} className="tabular-nums">
                  {valueFormat(series[0].values[c] ?? 0)}
                </text>
              )}
              {c % labelEvery === 0 && (
                <text x={M.left + c * band + band / 2} y={height - 8} textAnchor="middle" fontSize={12} fill={CHROME.ink2}>
                  {cat}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      {active !== null && (
        <ChartTooltip
          x={M.left + active * band + band / 2}
          y={y(Math.max(...series.map((s) => s.values[active] ?? 0)))}
          title={categories[active]}
          rows={series.map((s, i) => ({ name: s.name, value: valueFormat(s.values[active] ?? 0), color: colors[i] }))}
        />
      )}
    </div>
  );
}

interface BarChartCardProps {
  title: string;
  /** Header of the table view's first column, e.g. "Day" or "City". */
  categoryLabel?: string;
  description?: string;
  categories: string[];
  series: BarSeries[];
  valueFormat?: (n: number) => string;
  state?: ChartState;
  emptyText?: string;
  error?: { message: string; traceId?: string; onRetry?: () => void };
  height?: number;
}

/** A BarChart inside a ChartCard, with its legend and table view built from the same data. */
export function BarChartCard({ title, categoryLabel = "Category", description, categories, series, valueFormat = formatNumber, state, emptyText, error, height }: BarChartCardProps) {
  const empty = categories.length === 0 || series.length === 0;
  return (
    <ChartCard
      title={title}
      description={description}
      state={state ?? (empty ? "empty" : "ready")}
      emptyText={emptyText}
      error={error}
      legend={series.map((s, i) => ({ name: s.name, color: seriesColor(s.colorIndex ?? i) }))}
      table={{
        columns: [categoryLabel, ...series.map((s) => s.name)],
        rows: categories.map((cat, c) => [cat, ...series.map((s) => valueFormat(s.values[c] ?? 0))]),
      }}
    >
      {(width) => <BarChart label={title} categories={categories} series={series} width={width} height={height} valueFormat={valueFormat} />}
    </ChartCard>
  );
}
