import { ApiError, post } from "../lib/api";

/** A timeout leaves a booking's outcome uncertain; callers must retain its request key. */
export async function postWithDeadline<T>(path: string, body: unknown, options: { signal?: AbortSignal; idempotencyKey?: string } = {}) {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (options.signal?.aborted) abort();
  else options.signal?.addEventListener("abort", abort, { once: true });
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; abort(); }, 15000);
  try {
    return await post<T>(path, body, { ...options, signal: controller.signal });
  } catch (error) {
    if (timedOut && !options.signal?.aborted) throw new ApiError(0, "REQUEST_TIMEOUT", "The connection is taking too long. Please try again.");
    throw error;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", abort);
  }
}
