import { CircleAlert, CircleCheck, Info } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { cn } from "../lib/cn";

export type ToastTone = "success" | "info" | "error";
export interface ToastMessage {
  title: string;
  description?: string;
  tone?: ToastTone;
}

const ToastContext = createContext<{ show: (message: ToastMessage) => void } | null>(null);
const ICONS = { success: CircleCheck, info: Info, error: CircleAlert } as const;

/** One visible toast at a time, announced politely and never taking focus (ui-spec 14). Rare, important events only. */
export function ToastProvider({ children, durationMs = 6000 }: { children: ReactNode; durationMs?: number }) {
  const [current, setCurrent] = useState<(ToastMessage & { id: number }) | null>(null);
  const show = useCallback((message: ToastMessage) => setCurrent({ ...message, id: Date.now() + Math.random() }), []);

  useEffect(() => {
    if (!current) return;
    const timer = setTimeout(() => setCurrent(null), durationMs);
    return () => clearTimeout(timer);
  }, [current, durationMs]);

  const value = useMemo(() => ({ show }), [show]);
  const tone = current?.tone ?? "info";
  const Icon = ICONS[tone];
  return (
    <ToastContext.Provider value={value}>
      {children}
      <div role="status" aria-live="polite" className="fixed inset-x-4 bottom-20 z-50 sm:inset-x-auto sm:right-6 sm:w-96 lg:bottom-6">
        {current && (
          <div
            data-testid="toast"
            className={cn(
              "flex items-start gap-3 rounded-lg border bg-surface p-4 shadow-md",
              tone === "error" ? "border-danger" : "border-line",
            )}
          >
            <Icon className={cn("mt-0.5 size-5 shrink-0", tone === "error" ? "text-danger" : "text-accent")} aria-hidden="true" />
            <div className="flex-1">
              <p className="text-body font-medium">{current.title}</p>
              {current.description && <p className="text-small text-ink-2">{current.description}</p>}
            </div>
            <button type="button" onClick={() => setCurrent(null)} className="min-h-11 min-w-11 text-small text-ink-2 underline">
              Dismiss
            </button>
          </div>
        )}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const value = useContext(ToastContext);
  if (!value) throw new Error("useToast must be used inside <ToastProvider>");
  return value;
}
