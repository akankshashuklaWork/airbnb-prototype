import { ApiError } from "../lib/api";
import { mutate, propertyChanged } from "./data";

export type Action = "approve" | "decline" | "cancel";
export interface Decision {
  reservation: { reservation_id: string; row_version: number; check_in: string; check_out: string };
  action: Action; reason: string; key: string; attempted: boolean;
}
const pendingRequests = new Map<string, Promise<void>>();
export const actionInFlight = (decision: Decision | null) => !!decision && pendingRequests.has(decision.key);
export const definitive = (error: ApiError) => error.status >= 400 && error.status < 500 && error.status !== 401 && error.status !== 403;

export function readPending(storageKey: string): Decision | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey) ?? "null");
    if (saved?.attempted === true && ["approve", "decline", "cancel"].includes(saved.action)
      && typeof saved.reason === "string" && typeof saved.key === "string" && saved.key.length > 0
      && typeof saved.reservation?.reservation_id === "string" && Number.isInteger(saved.reservation.row_version)
      && /^\d{4}-\d{2}-\d{2}$/.test(saved.reservation.check_in) && /^\d{4}-\d{2}-\d{2}$/.test(saved.reservation.check_out)) return saved;
  } catch { /* Unavailable or invalid session storage has no recoverable action. */ }
  return null;
}

export function performAction(storageKey: string, propertyId: string, attempt: Decision): Promise<void> {
  const existing = pendingRequests.get(attempt.key);
  if (existing) return existing;
  try { sessionStorage.setItem(storageKey, JSON.stringify(attempt)); }
  catch { throw new ApiError(0, "STORAGE_UNAVAILABLE", "Your browser could not save this action for recovery. Enable session storage and try again."); }
  const clear = () => { try { sessionStorage.removeItem(storageKey); } catch { /* Replaying a completed key is safe. */ } };
  const request = mutate(`/bookings/${attempt.action}`, {
    reservation_id: attempt.reservation.reservation_id,
    ...(attempt.action === "approve" ? { expected_row_version: attempt.reservation.row_version } : attempt.reason.trim() ? { reason: attempt.reason.trim() } : {}),
  }, attempt.key).then(() => { clear(); }, error => { if (definitive(error)) clear(); throw error; }).finally(() => {
    pendingRequests.delete(attempt.key);
    propertyChanged(propertyId);
  });
  pendingRequests.set(attempt.key, request);
  return request;
}
