import { ApiError, post } from "../lib/api";

export const REASON_CATEGORIES = [
  { value: "WRONG_PROPERTY", label: "Wrong property" },
  { value: "MISSED_CONSTRAINT", label: "Missed a requirement" },
  { value: "SAFETY_CONCERN", label: "Safety concern" },
  { value: "BAD_EXPLANATION", label: "Explanation is unclear or incorrect" },
  { value: "OTHER", label: "Other" },
] as const;

export type DecisionReasonCategory = (typeof REASON_CATEGORIES)[number]["value"];
export type DecisionAction = "approve" | "edit" | "reject";
export type DecisionBody = Record<string, string>;

export interface DecisionAttempt {
  action: DecisionAction;
  key: string;
  body: DecisionBody;
}

const pendingRequests = new Map<string, Promise<void>>();

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isReasonCategory(value: unknown): value is DecisionReasonCategory {
  return REASON_CATEGORIES.some((category) => category.value === value);
}

function isDecisionAttempt(value: unknown): value is DecisionAttempt {
  if (!isRecord(value) || typeof value.key !== "string" || !value.key || !isRecord(value.body)) return false;
  if (value.action === "approve") return Object.keys(value.body).length === 0;
  if (value.action === "edit") {
    return typeof value.body.edited_text === "string"
      && value.body.edited_text.trim().length > 0
      && value.body.edited_text.length <= 1000
      && (value.body.note === undefined || typeof value.body.note === "string" && value.body.note.length <= 500);
  }
  if (value.action === "reject") {
    return isReasonCategory(value.body.reason_category)
      && typeof value.body.reason === "string"
      && value.body.reason.trim().length > 0
      && value.body.reason.length <= 500;
  }
  return false;
}

function storageKey(taskId: string): string {
  return `airbnb-prototype.ai-decision.${taskId}`;
}

export function readDecisionAttempt(taskId: string): DecisionAttempt | null {
  try {
    const saved: unknown = JSON.parse(sessionStorage.getItem(storageKey(taskId)) ?? "null");
    return isDecisionAttempt(saved) ? saved : null;
  } catch {
    return null;
  }
}

export function clearDecisionAttempt(taskId: string): void {
  try {
    sessionStorage.removeItem(storageKey(taskId));
  } catch {
    return;
  }
}

export function isDefinitiveDecisionError(error: unknown): error is ApiError {
  return error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 401 && error.status !== 403;
}

export function submitDecision(taskId: string, attempt: DecisionAttempt): Promise<void> {
  const requestId = `${taskId}:${attempt.key}`;
  const existing = pendingRequests.get(requestId);
  if (existing) return existing;

  try {
    sessionStorage.setItem(storageKey(taskId), JSON.stringify(attempt));
  } catch {
    throw new ApiError(0, "STORAGE_UNAVAILABLE", "Your browser could not save this decision for safe retry. Enable session storage and try again.");
  }

  const path = `/ai/tasks/${encodeURIComponent(taskId)}/${attempt.action === "reject" ? "reject" : "approve"}`;
  const request = post<unknown>(path, attempt.body, { idempotencyKey: attempt.key })
    .then(() => undefined)
    .finally(() => pendingRequests.delete(requestId));
  pendingRequests.set(requestId, request);
  return request;
}
