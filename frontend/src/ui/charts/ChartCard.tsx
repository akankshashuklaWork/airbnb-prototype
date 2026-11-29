import { Table2, ChartColumn } from "lucide-react";
import { useLayoutEffect, useId, useRef, useState, type ReactNode } from "react";
import { cn } from "../../lib/cn";
import { EmptyState, ErrorState, Skeleton } from "../States";

export type Cell = string | number;
export interface TableData {
  columns: string[];
  rows: Cell[][];
}
export interface LegendItem {
  name: string;
  color: string;
  shape?: "box" | "line";
}
export type ChartState = "ready" | "loading" | "empty" | "error";

interface ChartCardProps {
  title: string;
  description?: string;
  /** The chart's accessible twin: every value is reachable here without hovering (REQ-UI-06). */
  table: TableData;
  /** Shown only for two or more series; one series is named by the title. */
  legend?: LegendItem[];
  state?: ChartState;
  emptyText?: string;
  error?: { message: string; traceId?: string; onRetry?: () => void };
  /** Receives the measured plot width so the SVG is drawn in real pixels (text never scales down). */
  children: (width: number) => ReactNode;
  className?: string;
}

/** One card for every dashboard chart: title, optional legend, chart/table toggle and the loading/empty/error states. */
export function ChartCard({ title, description, table, legend, state = "ready", emptyText, error, children, className }: ChartCardProps) {
  const [asTable, setAsTable] = useState(false);
  const titleId = useId();
  const { ref, width } = useWidth();
  return (
    <figure aria-labelledby={titleId} className={cn("flex min-w-0 flex-col gap-3 rounded-lg border border-line bg-surface p-4", className)}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 id={titleId} className="text-h3 font-semibold">{title}</h3>
          {description && <p className="text-small text-ink-2">{description}</p>}
        </div>
        {state === "ready" && (
          <button
            type="button"
            aria-pressed={asTable}
            onClick={() => setAsTable((v) => !v)}
            className="inline-flex min-h-11 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-3 text-small text-ink-2 hover:bg-surface-muted"
          >
            {asTable ? <ChartColumn className="size-4" aria-hidden="true" /> : <Table2 className="size-4" aria-hidden="true" />}
            {asTable ? "Show chart" : "Show table"}
          </button>
        )}
      </div>
      {state === "ready" && legend && legend.length >= 2 && !asTable && <Legend items={legend} />}
      {/* min-w-0: let the plot shrink to the card; otherwise the first (fallback-width) render props the card open */}
      <div ref={ref} className="min-w-0">
        {state === "loading" && (
          <div role="status" aria-label={`Loading ${title}`}>
            <Skeleton className="h-56 w-full" />
          </div>
        )}
        {state === "empty" && <EmptyState title="No data yet" description={emptyText ?? "This chart fills in as activity is recorded."} />}
        {state === "error" && <ErrorState message={error?.message ?? "Could not load this chart"} traceId={error?.traceId} onRetry={error?.onRetry} />}
        {state === "ready" && (asTable ? <DataTable caption={title} data={table} /> : children(width))}
      </div>
    </figure>
  );
}

export function Legend({ items }: { items: LegendItem[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-small text-ink-2" aria-label="Legend">
      {items.map((item) => (
        <li key={item.name} className="inline-flex items-center gap-1.5">
          {item.shape === "line" ? (
            <span aria-hidden="true" className="h-0.5 w-3 rounded-full" style={{ background: item.color }} />
          ) : (
            <span aria-hidden="true" className="size-2.5 rounded-sm" style={{ background: item.color }} />
          )}
          {item.name}
        </li>
      ))}
    </ul>
  );
}

export function DataTable({ caption, data }: { caption: string; data: TableData }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-small">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {data.columns.map((c, i) => (
              <th key={c} scope="col" className={cn("border-b border-line py-2 pr-4 font-semibold", i > 0 && "text-right")}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((row, r) => (
            <tr key={r} className="border-b border-line last:border-0">
              {row.map((cell, i) =>
                i === 0 ? (
                  <th key={i} scope="row" className="py-2 pr-4 font-normal">{cell}</th>
                ) : (
                  <td key={i} className="py-2 pr-4 text-right tabular-nums">{typeof cell === "number" ? cell.toLocaleString("en-US") : cell}</td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Hover/focus readout. Values lead, labels follow; it repeats what the table view already holds (never gates). */
export function ChartTooltip({ x, y, rows, title }: { x: number; y: number; title: string; rows: { name: string; value: string; color: string }[] }) {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none absolute z-10 min-w-28 -translate-x-1/2 -translate-y-full rounded-md border border-line bg-surface px-3 py-2 text-small shadow-md"
      style={{ left: x, top: y - 8 }}
    >
      <p className="text-caption text-ink-3">{title}</p>
      {rows.map((r) => (
        <p key={r.name} className="flex items-center gap-2">
          <span className="h-0.5 w-3 rounded-full" style={{ background: r.color }} />
          <span className="font-semibold tabular-nums text-ink">{r.value}</span>
          <span className="text-ink-2">{r.name}</span>
        </p>
      ))}
    </div>
  );
}

const FALLBACK_WIDTH = 560; // jsdom and the first paint have no layout

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(FALLBACK_WIDTH);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const initialWidth = Math.round(el.getBoundingClientRect().width);
    if (initialWidth > 0) setWidth(initialWidth);
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      const w = Math.round(entry.contentRect.width);
      if (w > 0) setWidth(w);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return { ref, width };
}
