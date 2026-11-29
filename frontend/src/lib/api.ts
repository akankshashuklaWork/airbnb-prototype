/** Thin client for the REST API (docs/api-specification.md 1). All routes are POST with a JSON body. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly traceId?: string,
    readonly details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export interface ApiResult<T> {
  data: T;
  traceId?: string;
  page?: { page: number; page_size: number; total: number };
  summary?: { count: number; average: number };
}

interface Config {
  getToken: () => string | null;
  /** Called on a 401 from any route except login, so the app can sign the user out. */
  onUnauthorized: (code: string) => void;
}

let config: Config = { getToken: () => null, onUnauthorized: () => undefined };

export function configureApi(next: Config): void {
  config = next;
}

type Options = { idempotencyKey?: string; signal?: AbortSignal };

export const post = <T>(path: string, body: unknown = {}, options: Options = {}) => call<T>("POST", path, body, options);
/** The AI and analytics services have a few plain GET routes (docs/api-specification.md 7 and 8). */
export const get = <T>(path: string, options: Options = {}) => call<T>("GET", path, undefined, options);

async function call<T>(method: "GET" | "POST", path: string, body: unknown, options: Options): Promise<ApiResult<T>> {
  const headers: Record<string, string> = method === "POST" ? { "Content-Type": "application/json" } : {};
  const token = config.getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.idempotencyKey) headers["Idempotency-Key"] = options.idempotencyKey;

  let response: Response;
  try {
    response = await fetch(path, { method, headers, body: method === "POST" ? JSON.stringify(body) : undefined, signal: options.signal });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the server. Check your connection and try again.");
  }

  let payload: any = null; // the envelope is read field by field with optional chaining
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  const traceId: string | undefined = payload?.trace_id ?? payload?.error?.trace_id ?? response.headers.get("X-Trace-Id") ?? undefined;

  if (!response.ok) {
    const error = new ApiError(
      response.status,
      payload?.error?.code ?? `HTTP_${response.status}`,
      payload?.error?.message ?? "Something went wrong. Please try again.",
      traceId,
      payload?.error?.details,
    );
    if (response.status === 401 && path !== "/auth/login" && !options.signal?.aborted && config.getToken() === token) config.onUnauthorized(error.code);
    throw error;
  }
  return { data: payload.data as T, traceId, page: payload.page, ...(payload.summary ? { summary: payload.summary } : {}) };
}
