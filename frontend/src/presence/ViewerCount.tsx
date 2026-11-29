import { useEffect, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { gatewayUrl } from "../lib/useWebSocket";

export function ViewerCount({ propertyId }: { propertyId: string }) {
  const { session } = useAuth();
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => {
    setCount(null);
    if (!session || session.user.role !== "guest") return;
    let stopped = false;
    let socket: WebSocket | null = null;
    let reconnect: ReturnType<typeof setTimeout> | undefined;
    let heartbeat: ReturnType<typeof setInterval> | undefined;
    let freshness: ReturnType<typeof setTimeout> | undefined;
    let delay = 1000;
    const send = (action: string) => {
      if (socket?.readyState === 1) socket.send(JSON.stringify({ action, property_id: propertyId }));
    };
    const hide = () => { clearTimeout(freshness); setCount(null); };
    function schedule() {
      if (stopped) return;
      hide(); clearInterval(heartbeat); clearTimeout(reconnect);
      reconnect = setTimeout(connect, delay); delay = Math.min(delay * 2, 15000);
    }
    function connect() {
      if (stopped) return;
      try { socket = new WebSocket(gatewayUrl(session!.token)); } catch { schedule(); return; }
      const current = socket;
      current.onopen = () => {
        if (stopped || current !== socket) return;
        delay = 1000; send("presence_join");
        heartbeat = setInterval(() => send("presence_join"), 15000);
      };
      current.onmessage = event => {
        if (stopped || current !== socket) return;
        try {
          const frame = JSON.parse(String(event.data));
          if (frame.channel !== `property:${propertyId}`) return;
          if (frame.type === "error") { hide(); return; }
          if (frame.type !== "presence" || !Number.isInteger(frame.data?.count) || frame.data.count < 1) return;
          setCount(frame.data.count); clearTimeout(freshness); freshness = setTimeout(hide, 5000);
        } catch {}
      };
      current.onerror = () => { hide(); current.close(); };
      current.onclose = schedule;
    }
    connect();
    return () => {
      stopped = true; clearTimeout(reconnect); clearTimeout(freshness); clearInterval(heartbeat);
      if (socket) { socket.onopen = null; socket.onmessage = null; socket.onclose = null; socket.onerror = null; send("presence_leave"); socket.close(); }
    };
  }, [propertyId, session?.token, session?.user.role]);
  return count === null ? null : <p className="mt-2 text-small text-ink-2" role="status">{count} {count === 1 ? "guest" : "guests"} viewing · including you</p>;
}
