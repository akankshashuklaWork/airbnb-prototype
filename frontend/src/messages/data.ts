import { useEffect, useState } from "react";
import type { Role } from "../auth/AuthContext";
import { ApiError, post, type ApiResult } from "../lib/api";

export interface Message {
  message_id: string; thread_id: string; sender_id: string; receiver_id: string;
  timestamp: string; message_text: string; delivery_status: "SENT" | "DELIVERED" | "READ";
}
export interface Thread {
  thread_id: string; participants: { user_id: string; role: Role }[];
  property_id: string | null; reservation_id?: string | null; unread_count: number; last_message: Message | null;
}
export const problem = (error: unknown) => error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Please try again.");
export const dateLabel = (value: string) => new Date(value).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

export function useLoad<T>(load: (signal: AbortSignal) => Promise<ApiResult<T>>) {
  const [result, setResult] = useState<ApiResult<T> | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    load(controller.signal).then(value => { if (!controller.signal.aborted) setResult(value); }).catch(error => {
      if (!controller.signal.aborted) setError(problem(error));
    });
    return () => controller.abort();
  }, [load]);
  return { result, error };
}

export function useThreadLabels(thread: Thread, ownId: string) {
  const other = thread.participants.find(person => person.user_id !== ownId);
  const [name, setName] = useState(other?.role === "host" ? "Host" : "Guest");
  const [place, setPlace] = useState(thread.property_id ? "Stay details unavailable" : "General conversation");
  useEffect(() => {
    const controller = new AbortController();
    setName(other?.role === "host" ? "Host" : "Guest");
    if (other) post<{ name?: string; first_name?: string; last_name?: string }>(`/${other.role}s/get`, { [`${other.role}_id`]: other.user_id }, { signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) setName(data.name || [data.first_name, data.last_name].filter(Boolean).join(" ") || "Your contact"); }).catch(() => {});
    setPlace(thread.property_id ? "Stay details unavailable" : "General conversation");
    if (thread.property_id) post<{ title: string; city: string }>("/properties/get", { property_id: thread.property_id }, { signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) setPlace([data.title, data.city].filter(Boolean).join(" · ")); }).catch(() => {});
    return () => controller.abort();
  }, [other?.role, other?.user_id, thread.property_id]);
  return { name, place };
}

export function mergeMessages(current: Message[], incoming: Message[]) {
  const rows = new Map(current.map(row => [row.message_id, row]));
  incoming.forEach(row => rows.set(row.message_id, row));
  return [...rows.values()].sort((a, b) => a.timestamp.localeCompare(b.timestamp) || a.message_id.localeCompare(b.message_id));
}
