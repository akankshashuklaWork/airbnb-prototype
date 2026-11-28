import { useEffect, useState } from "react";
import { ApiError, post, type ApiResult } from "../lib/api";
import { Button, ErrorState } from "../ui";

const listeners = new Map<string, Set<() => void>>();
export function onPropertyChanged(propertyId: string, listener: () => void) {
  const subscribers = listeners.get(propertyId) ?? new Set<() => void>();
  subscribers.add(listener); listeners.set(propertyId, subscribers);
  return () => { subscribers.delete(listener); if (!subscribers.size) listeners.delete(propertyId); };
}
export function propertyChanged(propertyId: string) {
  listeners.get(propertyId)?.forEach(listener => listener());
}

export const date = (value: string) => new Date(`${value}T00:00:00Z`);
export const iso = (value: Date) => value.toISOString().slice(0, 10);
export const addDays = (value: string, days: number) => iso(new Date(date(value).getTime() + days * 86400000));
export const shortDate = (value: string) => date(value).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
export const money = (value: number) => currency.format(value);

export async function mutate<T>(path: string, body: unknown, idempotencyKey?: string) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  try { return await post<T>(path, body, { idempotencyKey, signal: controller.signal }); }
  catch (error) {
    if (controller.signal.aborted) throw new ApiError(0, "TIMEOUT", "The server has not confirmed the change. Retry to check the result.");
    throw error;
  } finally { clearTimeout(timer); }
}

/** A changed property/filter never renders the previous query's data, even before effects run. */
export function useHostQuery<T>(path: string, body: unknown, propertyId?: string) {
  const [revision, setRevision] = useState(0);
  useEffect(() => propertyId ? onPropertyChanged(propertyId, () => setRevision(v => v + 1)) : undefined, [propertyId]);
  const key = JSON.stringify([path, body, revision]);
  const base = JSON.stringify([path, body]);
  const [state, setState] = useState<{ key: string; base: string; result?: ApiResult<T>; error?: ApiError }>({ key: "", base: "" });
  useEffect(() => {
    // Same query, only refreshed (a push, or the host's own action): keep what is on screen until the new answer arrives.
    setState(previous => ({ key, base, result: previous.base === base ? previous.result : undefined }));
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    let active = true;
    const [url, payload] = JSON.parse(key);
    post<T>(url, payload, { signal: controller.signal }).then(
      result => { if (active) setState({ key, base, result }); },
      error => { if (active) setState({ key, base, error: controller.signal.aborted ? new ApiError(0, "TIMEOUT", "Loading took too long. Please try again.") : error }); },
    ).finally(() => clearTimeout(timer));
    return () => { active = false; clearTimeout(timer); controller.abort(); };
  }, [key]);
  // A different query (another filter or page) never shows the previous one's data; a refresh of this one does.
  const current = state.key === key || state.base === base ? state : undefined;
  return { result: current?.result, error: current?.error, reload: () => setRevision(v => v + 1) };
}

export function QueryError({ error, retry }: { error: ApiError; retry: () => void }) {
  return <ErrorState message={error.message} traceId={error.traceId} onRetry={retry} />;
}

export function Pagination({ page, total, size, onChange, disabled = false }: { page: number; total: number; size: number; onChange: (page: number) => void; disabled?: boolean }) {
  if (total <= size && page === 1) return null;
  return <nav aria-label="Pagination" className="mt-6 flex items-center justify-between gap-3 text-small">
    <Button variant="secondary" disabled={disabled || page === 1} onClick={() => onChange(page - 1)}>Previous</Button>
    <span>Page {page} of {Math.max(1, Math.ceil(total / size))}</span>
    <Button variant="secondary" disabled={disabled || page * size >= total} onClick={() => onChange(page + 1)}>Next</Button>
  </nav>;
}
