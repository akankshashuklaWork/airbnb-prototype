import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { submitRequest, useDebateStream } from "./ai";

class FakeSocket {
  static all: FakeSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  onclose: ((e: { code: number }) => void) | null = null;
  closed = false;
  constructor(readonly url: string) { FakeSocket.all.push(this); }
  close() { this.closed = true; }
  open() { act(() => this.onopen?.()); }
  send(m: object) { act(() => this.onmessage?.({ data: JSON.stringify(m) })); }
  end(code: number) { act(() => this.onclose?.({ code })); }
}
const factory = (url: string) => new FakeSocket(url) as unknown as WebSocket;
const opinion = (seq: number, agent: string) => ({ seq, type: "debate_message", event_type: "debate.round.0.opinion", agent, timestamp: `2026-11-24T12:00:0${seq}.000Z`, payload: { agent, top1: "p1", confidence: 0.5, reasons: [] }, replay: false });

beforeEach(() => { FakeSocket.all = []; vi.useFakeTimers(); });
afterEach(() => vi.useRealTimers());

describe("useDebateStream", () => {
  it("connects to the task's stream with the token, then shows what arrives, once", () => {
    const { result } = renderHook(() => useDebateStream("task-1", "tok en", factory));
    const [ws] = FakeSocket.all;
    expect(ws.url).toMatch(/\/ai\/tasks\/task-1\/stream\?token=tok%20en$/);
    expect(result.current.state).toBe("connecting");
    ws.open();
    expect(result.current.state).toBe("live");
    ws.send({ type: "state_change", state: "WAITING", at: "2026-11-24T12:00:00.000Z", replay: true });
    ws.send(opinion(1, "matcher"));
    ws.send(opinion(1, "matcher"));
    ws.send({ type: "ping" });
    ws.send({ type: "error", message: "stream interrupted" });
    expect(result.current.debate.opinions).toHaveLength(1);
    expect(result.current.debate.taskState).toBe("WAITING");
  });

  it("reconnects after a drop, waits longer while it cannot connect, and shows nothing twice when the server replays", () => {
    const { result } = renderHook(() => useDebateStream("task-1", "tok", factory));
    FakeSocket.all[0].open();
    FakeSocket.all[0].send(opinion(1, "matcher"));
    FakeSocket.all[0].end(1006);
    expect(result.current.state).toBe("reconnecting");
    act(() => vi.advanceTimersByTime(999));
    expect(FakeSocket.all).toHaveLength(1);
    act(() => vi.advanceTimersByTime(2));
    expect(FakeSocket.all).toHaveLength(2);
    FakeSocket.all[1].open();
    FakeSocket.all[1].send(opinion(1, "matcher")); // the replay
    FakeSocket.all[1].send(opinion(2, "risk"));
    expect(result.current.state).toBe("live");
    expect(result.current.debate.opinions.map((o) => o.agent)).toEqual(["matcher", "risk"]);
    FakeSocket.all[1].end(1006); // it had connected, so the wait starts again at 1 s
    act(() => vi.advanceTimersByTime(1001));
    expect(FakeSocket.all).toHaveLength(3);
    FakeSocket.all[2].end(1006); // never connected: the wait doubles
    act(() => vi.advanceTimersByTime(1999));
    expect(FakeSocket.all).toHaveLength(3);
    act(() => vi.advanceTimersByTime(2));
    expect(FakeSocket.all).toHaveLength(4);
  });

  it.each([[4401, "signin"], [4404, "notfound"]])("close code %i is final: it says why and does not retry", (code, why) => {
    const { result } = renderHook(() => useDebateStream("task-1", "tok", factory));
    FakeSocket.all[0].open();
    FakeSocket.all[0].end(code);
    expect(result.current).toMatchObject({ state: "closed", stop: why });
    act(() => vi.advanceTimersByTime(60000));
    expect(FakeSocket.all).toHaveLength(1);
  });

  it("closes the socket and stops retrying when the screen goes away", () => {
    const { unmount } = renderHook(() => useDebateStream("task-1", "tok", factory));
    FakeSocket.all[0].open();
    unmount();
    expect(FakeSocket.all[0].closed).toBe(true);
    FakeSocket.all[0].end(1006);
    act(() => vi.advanceTimersByTime(60000));
    expect(FakeSocket.all).toHaveLength(1);
  });

  it("does nothing without a task or a token", () => {
    renderHook(() => useDebateStream(undefined, "tok", factory));
    renderHook(() => useDebateStream("task-1", undefined, factory));
    expect(FakeSocket.all).toHaveLength(0);
  });
});

describe("submitRequest", () => {
  afterEach(() => vi.unstubAllGlobals());
  it("posts the trimmed question with an idempotency key and returns the task", async () => {
    vi.useRealTimers();
    const calls: any[] = [];
    vi.stubGlobal("fetch", vi.fn(async (path: string, init: RequestInit) => {
      calls.push({ path, init });
      return new Response(JSON.stringify({ data: { task_id: "task-9", state: "WAITING" }, trace_id: "t" }), { status: 202 });
    }));
    const out = await submitRequest("  Two nights in Rome with parking  ");
    expect(out).toEqual({ task_id: "task-9", state: "WAITING" });
    expect(calls[0].path).toBe("/ai/requests");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ request_text: "Two nights in Rome with parking" });
    expect((calls[0].init.headers as Record<string, string>)["Idempotency-Key"]).toMatch(/^ask-[0-9a-f-]{36}$/);
  });
});
