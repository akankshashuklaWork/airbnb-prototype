import { vi } from "vitest";

type Handler = (body: any) => { status?: number; body: unknown } | Promise<{ status?: number; body: unknown }>;
export const log: { calls: { path: string; body: any }[] } = { calls: [] };

/** A fake API: answers by route and records what was sent. */
export function server(routes: Record<string, Handler>) {
  log.calls = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init: RequestInit) => {
      const body = init.body === undefined ? {} : JSON.parse(String(init.body));
      log.calls.push({ path, body });
      const handler = routes[path];
      const out = handler ? await handler(body) : { status: 404, body: { error: { code: "NOT_FOUND", message: "nope" } } };
      return new Response(JSON.stringify(out.body), { status: out.status ?? 200 });
    }),
  );
}
export const ok = (data: unknown) => ({ body: { data, trace_id: "trace-t" } });
export const fail = (status: number, code: string, message: string, details?: unknown) => ({
  status,
  body: { error: { code, message, details, trace_id: "trace-err" } },
});
export const session = (role: "guest" | "host") => ok({ token: "tok", expires_in: 3600, user: { id: `${role}-1`, role } });
