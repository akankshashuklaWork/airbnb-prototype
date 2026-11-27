import { useState, type KeyboardEvent, type PointerEvent } from "react";
import { ChartCard, ChartTooltip, type ChartState } from "./ChartCard";
import { CHROME, seriesColor } from "./palette";
import { formatNumber, niceTicks, tickFormatter } from "./scale";

export interface LineSeries {
  name: string;
  values: number[];
  /** Stable colour slot for this entity (colour follows the series, not its rank). */
  colorIndex?: number;
}

interface LineChartProps {
  categories: string[];
  series: LineSeries[];
  width: number;
  height?: number;
  valueFormat?: (n: number) => string;
  /** Soft 10% wash under a single series. */
  area?: boolean;
  label: string;
}

const M = { top: 16, right: 16, bottom: 28, left: 44 };

/** Change over time: 2px lines, end dots with a surface ring, crosshair that snaps to the nearest point. */
export function LineChart({ categories, series, width, height = 220, valueFormat = formatNumber, area = false, label }: LineChartProps) {
  const [active, setActive] = useState<number | null>(null);
  const n = categories.length;
  const plotW = Math.max(width - M.left - M.right, 40);
  const plotH = height - M.top - M.bottom;
  const ticks = niceTicks(Math.max(0, ...series.flatMap((s) => s.values)));
  const top = ticks[ticks.length - 1];
  const fmtTick = tickFormatter(top);
  const x = (i: number) => M.left + (n <= 1 ? plotW / 2 : (i / (n - 1)) * plotW);
  const y = (v: number) => M.top + plotH - (v / top) * plotH;
  const colors = series.map((s, i) => seriesColor(s.colorIndex ?? i));
  const labelEvery = Math.max(1, Math.ceil(n / Math.max(1, Math.floor(plotW / 64))));
  const last = n - 1;

  const onPointerMove = (e: PointerEvent<SVGRectElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const rel = (e.clientX - box.left) / Math.max(box.width, 1);
    setActive(Math.min(last, Math.max(0, Math.round(rel * last))));
  };
  const onKeyDown = (e: KeyboardEvent<SVGRectElement>) => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      const step = e.key === "ArrowRight" ? 1 : -1;
      setActive((a) => Math.min(last, Math.max(0, (a ?? last) + step)));
    }
  };

  return (
    <div className="relative">
      <svg width={width} height={height} role="group" aria-label={label} className="block overflow-visible">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={M.left} x2={M.left + plotW} y1={y(t)} y2={y(t)} stroke={t === 0 ? CHROME.axis : CHROME.grid} strokeWidth={1} />
            <text x={M.left - 8} y={y(t)} dy="0.32em" textAnchor="end" fontSize={12} fill={CHROME.ink2} className="tabular-nums">
              {fmtTick(t)}
            </text>
          </g>
        ))}
        {categories.map((cat, i) =>
          // every k-th date plus the last one; a regular label too close to the last is dropped so they never collide
          (i % labelEvery === 0 && (i === last || last - i >= labelEvery)) || i === last ? (
            <text key={cat} x={x(i)} y={height - 8} textAnchor={i === 0 ? "start" : i === last ? "end" : "middle"} fontSize={12} fill={CHROME.ink2}>
              {cat}
            </text>
          ) : null,
        )}
        {area && series.length === 1 && n > 1 && (
          <path
            d={`M${x(0)},${y(0)}` + series[0].values.map((v, i) => `L${x(i)},${y(v)}`).join("") + `L${x(last)},${y(0)}Z`}
            fill={colors[0]}
            opacity={0.1}
          />
        )}
        {series.map((s, si) => (
          <path
            key={s.name}
            d={s.values.map((v, i) => `${i === 0 ? "M" : "L"}${x(i)},${y(v)}`).join("")}
            fill="none"
            stroke={colors[si]}
            strokeWidth={2}
            strokeLinejoin="round"
            strokeLinecap="round"
          />
        ))}
        {active !== null && <line x1={x(active)} x2={x(active)} y1={M.top} y2={M.top + plotH} stroke={CHROME.axis} strokeWidth={1} />}
        {series.map((s, si) => {
          const at = active ?? last; // end dots by default, the crosshair's points while reading
          return <circle key={s.name} cx={x(at)} cy={y(s.values[at] ?? 0)} r={4} fill={colors[si]} stroke={CHROME.surface} strokeWidth={2} />;
        })}
        {series.length === 1 && active === null && (() => {
          const end = series[0].values[last] ?? 0;
          const before = series[0].values[last - 1] ?? end;
          // the label sits on the side the line does NOT arrive from, so the line never crosses it
          const dy = before > end ? 18 : -10;
          return (
            // white halo (painted under the glyphs) keeps the label readable where a steep segment passes behind it
            <text x={x(last) - 8} y={y(end) + dy} textAnchor="end" fontSize={12} fill={CHROME.ink2} stroke={CHROME.surface} strokeWidth={3} paintOrder="stroke" className="tabular-nums">
              {valueFormat(end)}
            </text>
          );
        })()}
        <rect
          x={M.left}
          y={M.top}
          width={plotW}
          height={plotH}
          fill="transparent"
          tabIndex={0}
          role="img"
          aria-label={`${label}. Use the left and right arrow keys to read each point; every value is also in the table view.`}
          onPointerMove={onPointerMove}
          onPointerLeave={() => setActive(null)}
          onKeyDown={onKeyDown}
          onFocus={() => setActive(last)}
          onBlur={() => setActive(null)}
          className="outline-none focus-visible:stroke-focus"
          strokeWidth={2}
        />
      </svg>
      {active !== null && (
        <ChartTooltip
          x={x(active)}
          y={y(Math.max(...series.map((s) => s.values[active] ?? 0)))}
          title={categories[active]}
          rows={series.map((s, i) => ({ name: s.name, value: valueFormat(s.values[active] ?? 0), color: colors[i] }))}
        />
      )}
    </div>
  );
}

interface LineChartCardProps {
  title: string;
  description?: string;
  categoryLabel?: string;
  categories: string[];
  series: LineSeries[];
  valueFormat?: (n: number) => string;
  area?: boolean;
  state?: ChartState;
  emptyText?: string;
  error?: { message: string; traceId?: string; onRetry?: () => void };
  height?: number;
}

export function LineChartCard({ title, description, categoryLabel = "Date", categories, series, valueFormat = formatNumber, area, state, emptyText, error, height }: LineChartCardProps) {
  const empty = categories.length === 0 || series.length === 0;
  return (
    <ChartCard
      title={title}
      description={description}
      state={state ?? (empty ? "empty" : "ready")}
      emptyText={emptyText}
      error={error}
      legend={series.map((s, i) => ({ name: s.name, color: seriesColor(s.colorIndex ?? i), shape: "line" as const }))}
      table={{
        columns: [categoryLabel, ...series.map((s) => s.name)],
        rows: categories.map((cat, c) => [cat, ...series.map((s) => valueFormat(s.values[c] ?? 0))]),
      }}
    >
      {(width) => <LineChart label={title} categories={categories} series={series} width={width} height={height} valueFormat={valueFormat} area={area} />}
    </ChartCard>
  );
}
