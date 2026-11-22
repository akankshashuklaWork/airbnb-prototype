import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useWebSocket } from "./useWebSocket";

class FakeSocket {
  static all: FakeSocket[] = [];
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  constructor(readonly url: string) {
    FakeSocket.all.push(this);
  }
  send(data: string) {
    this.sent.push(data);
  }
  close() {
    this.onclose?.();
  }
}
const factory = (url: string) => new FakeSocket(url) as unknown as WebSocket;

beforeEach(() => {
  FakeSocket.all = [];
  vi.useFakeTimers();
});
afterEach(() => vi.useRealTimers());

describe("useWebSocket", () => {
  it("subscribes to every channel when it opens and delivers parsed messages", () => {
    const onMessage = vi.fn();
    const { result } = renderHook(() => useWebSocket({ url: "ws://x", channels: ["user:1", "property:2"], onMessage, socketFactory: factory }));
    expect(result.current).toBe("connecting");
    act(() => FakeSocket.all[0].onopen?.());
    expect(result.current).toBe("open");
    expect(FakeSocket.all[0].sent.map((s) => JSON.parse(s))).toEqual([
      { action: "subscribe", channel: "user:1" },
      { action: "subscribe", channel: "property:2" },
    ]);
    act(() => FakeSocket.all[0].onmessage?.({ data: JSON.stringify({ type: "presence" }) }));
    act(() => FakeSocket.all[0].onmessage?.({ data: "not json" })); // ignored, no crash
    expect(onMessage).toHaveBeenCalledTimes(1);
    expect(onMessage).toHaveBeenCalledWith({ type: "presence" });
  });

  it("reconnects with backoff, resubscribes and calls onReconnect", () => {
    const onReconnect = vi.fn();
    const { result } = renderHook(() =>
      useWebSocket({ url: "ws://x", channels: ["user:1"], onMessage: vi.fn(), onReconnect, socketFactory: factory }),
    );
    act(() => FakeSocket.all[0].onopen?.());
    act(() => FakeSocket.all[0].onclose?.());
    expect(result.current).toBe("reconnecting");
    act(() => vi.advanceTimersByTime(1000));
    expect(FakeSocket.all).toHaveLength(2);
    act(() => FakeSocket.all[1].onopen?.());
    expect(result.current).toBe("open");
    expect(FakeSocket.all[1].sent).toHaveLength(1);
    expect(onReconnect).toHaveBeenCalledTimes(1);
  });

  it("says 'unavailable' when the gateway was never reachable, and keeps retrying quietly", () => {
    const { result } = renderHook(() => useWebSocket({ url: "ws://x", channels: [], onMessage: vi.fn(), socketFactory: factory }));
    act(() => FakeSocket.all[0].onclose?.());
    expect(result.current).toBe("unavailable");
    act(() => vi.advanceTimersByTime(1000));
    act(() => FakeSocket.all[1].onclose?.());
    act(() => vi.advanceTimersByTime(1999));
    expect(FakeSocket.all).toHaveLength(2); // second wait is 2 s (backoff doubled)
    act(() => vi.advanceTimersByTime(1));
    expect(FakeSocket.all).toHaveLength(3);
  });

  it("stays idle when signed out (url null) and closes on unmount", () => {
    const idle = renderHook(() => useWebSocket({ url: null, channels: [], onMessage: vi.fn(), socketFactory: factory }));
    expect(idle.result.current).toBe("unavailable");
    expect(FakeSocket.all).toHaveLength(0);
    const live = renderHook(() => useWebSocket({ url: "ws://x", channels: [], onMessage: vi.fn(), socketFactory: factory }));
    live.unmount();
    act(() => vi.advanceTimersByTime(60000));
    expect(FakeSocket.all).toHaveLength(1); // no reconnect after unmount
  });
});
