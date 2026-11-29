import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, configureApi, post } from "./api";

function respond(status: number, body: unknown, headers: Record<string, string> = {}) {
  return vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status, headers }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  configureApi({ getToken: () => null, onUnauthorized: () => undefined });
});

describe("api client", () => {
  it("preserves the review summary separately from page totals", async () => {
    vi.stubGlobal("fetch", respond(200, { data: [], page: { page: 2, page_size: 5, total: 8 }, summary: { count: 8, average: 4.125 } }));
    expect((await post("/reviews/byProperty", { property_id: "place-1", page: 2 })).summary).toEqual({ count: 8, average: 4.125 });
  });
  it("sends JSON, the bearer token and the idempotency key, and returns data + trace id + page", async () => {
    const fetchMock = respond(200, { data: [1], trace_id: "trace-1", page: { page: 1, page_size: 20, total: 1 } });
    vi.stubGlobal("fetch", fetchMock);
    configureApi({ getToken: () => "tok", onUnauthorized: vi.fn() });
    const result = await post<number[]>("/guests/search", { q: "a" }, { idempotencyKey: "k-1" });
    expect(result).toEqual({ data: [1], traceId: "trace-1", page: { page: 1, page_size: 20, total: 1 } });
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/guests/search");
    expect(init.method).toBe("POST");
    expect(init.headers).toMatchObject({ Authorization: "Bearer tok", "Idempotency-Key": "k-1" });
    expect(init.body).toBe(JSON.stringify({ q: "a" }));
  });

  it("turns an error envelope into an ApiError with code, message and trace id", async () => {
    vi.stubGlobal("fetch", respond(409, { error: { code: "DUPLICATE_EMAIL", message: "exists", trace_id: "trace-9" } }));
    await expect(post("/guests/create", {})).rejects.toMatchObject({
      status: 409, code: "DUPLICATE_EMAIL", message: "exists", traceId: "trace-9",
    });
  });

  it("calls onUnauthorized on a 401, except for the login route itself", async () => {
    const onUnauthorized = vi.fn();
    configureApi({ getToken: () => "tok", onUnauthorized });
    vi.stubGlobal("fetch", respond(401, { error: { code: "TOKEN_EXPIRED", message: "expired" } }));
    await expect(post("/guests/get", {})).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorized).toHaveBeenCalledWith("TOKEN_EXPIRED");
    onUnauthorized.mockClear();
    await expect(post("/auth/login", {})).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("does not sign out a new session when an abandoned request returns a late 401", async () => {
    let finish!: (response: Response) => void;
    let token = "old-token";
    const onUnauthorized = vi.fn();
    configureApi({ getToken: () => token, onUnauthorized });
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(resolve => { finish = resolve; })));
    const controller = new AbortController();
    const pending = post("/reviews/create", {}, { signal: controller.signal });
    token = "new-token";
    controller.abort();
    finish(new Response(JSON.stringify({ error: { code: "TOKEN_EXPIRED", message: "Expired" } }), { status: 401 }));
    await expect(pending).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("reports an unreachable server as NETWORK_ERROR, and a non-JSON failure by its status", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));
    await expect(post("/x")).rejects.toMatchObject({ status: 0, code: "NETWORK_ERROR" });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>bad gateway</html>", { status: 502 })));
    await expect(post("/x")).rejects.toMatchObject({ status: 502, code: "HTTP_502" });
  });
});
