import { useState } from "react";
import { ChartCard, ChartTooltip, type ChartState } from "./ChartCard";
import { CHROME, STAGES } from "./palette";
import { barPath, formatNumber } from "./scale";

export interface FunnelStage {
  name: string;
  value: number;
}

const ROW = 52; // label line + 20px bar + air
const BAR = 20;
const pct = (part: number, whole: number) => (whole > 0 ? `${Math.round((part / whole) * 100)}%` : "Not available");

/** Ordered steps (views -> saves -> requests -> approved): one-hue ramp, bars scaled to the largest observed stage. */
export function FunnelChart({ stages, width, label, valueFormat = formatNumber }: { stages: FunnelStage[]; width: number; label: string; valueFormat?: (n: number) => string }) {
  const [active, setActive] = useState<number | null>(null);
  if (stages.length > STAGES.length) throw new Error(`Funnels support ${STAGES.length} stages`);
  const first = stages[0]?.value ?? 0;
  const largest = Math.max(0, ...stages.map(stage => stage.value));
  const height = stages.length * ROW;
  return (
    <div className="relative">
      <svg width={width} height={height} role="group" aria-label={label} className="block overflow-visible">
        {stages.map((s, i) => {
          const y0 = i * ROW;
          const w = largest > 0 ? Math.max((s.value / largest) * width, s.value > 0 ? 2 : 0) : 0;
          const prev = i > 0 ? `, ${pct(s.value, stages[i - 1].value)} of ${stages[i - 1].name}` : "";
          return (
            <g
              key={s.name}
              tabIndex={0}
              role="img"
              aria-label={`${s.name}: ${valueFormat(s.value)}, ${pct(s.value, first)} of ${stages[0].name}${prev}`}
              onPointerEnter={() => setActive(i)}
              onPointerLeave={() => setActive(null)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
              className="outline-none [&:focus-visible>.hit]:stroke-focus"
            >
              <rect className="hit" x={0} y={y0} width={width} height={ROW - 4} fill="transparent" strokeWidth={2} />
              <text x={0} y={y0 + 16} fontSize={13} fill={CHROME.ink2}>{s.name}</text>
              <text x={width} y={y0 + 16} textAnchor="end" fontSize={13} fill={CHROME.ink2} className="tabular-nums">
                {valueFormat(s.value)} · {pct(s.value, first)}
              </text>
              <rect x={0} y={y0 + 24} width={width} height={BAR} rx={4} fill={CHROME.grid} opacity={0.5} />
              <path d={barPath(0, y0 + 24, w, BAR)} fill={STAGES[i]} />
            </g>
          );
        })}
      </svg>
      {active !== null && active > 0 && (
        <ChartTooltip
          x={width / 2} // the middle of the track is empty; the stage name (left) and count (right) stay visible
          y={active * ROW + 24}
          title={`${stages[active].name}, from ${stages[active - 1].name}`}
          rows={[{ name: "conversion", value: `${pct(stages[active].value, stages[active - 1].value)}`, color: STAGES[active] }]}
        />
      )}
    </div>
  );
}

export function FunnelCard({ title, description, stages, valueFormat = formatNumber, state, emptyText, error }: {
  title: string;
  description?: string;
  stages: FunnelStage[];
  valueFormat?: (n: number) => string;
  state?: ChartState;
  emptyText?: string;
  error?: { message: string; traceId?: string; onRetry?: () => void };
}) {
  const first = stages[0]?.value ?? 0;
  return (
    <ChartCard
      title={title}
      description={description}
      state={state ?? (stages.length === 0 || stages.every(stage => stage.value === 0) ? "empty" : "ready")}
      emptyText={emptyText}
      error={error}
      table={{
        columns: ["Step", "Count", `% of ${stages[0]?.name ?? "first step"}`, "% of previous step"],
        rows: stages.map((s, i) => [s.name, valueFormat(s.value), `${pct(s.value, first)}`, i === 0 ? "-" : `${pct(s.value, stages[i - 1].value)}`]),
      }}
    >
      {(width) => <FunnelChart label={title} stages={stages} width={width} valueFormat={valueFormat} />}
    </ChartCard>
  );
}
