import { useEffect, useRef, useState } from "react";

export type ConnectionState = "connecting" | "open" | "reconnecting" | "unavailable";

export function gatewayUrl(token: string): string {
  const base = import.meta.env.VITE_WS_URL ?? `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`;
  return `${base}?token=${encodeURIComponent(token)}`;
}

interface Options {
  url: string | null;
  channels: string[];
  onMessage: (message: any) => void;
  onReconnect?: () => void;
  socketFactory?: (url: string) => WebSocket;
}

const MIN_DELAY_MS = 1000;
const MAX_DELAY_MS = 15000;

export function useWebSocket({ url, channels, onMessage, onReconnect, socketFactory }: Options): ConnectionState {
  const [state, setState] = useState<ConnectionState>("connecting");
  const handlers = useRef({ onMessage, onReconnect });
  handlers.current = { onMessage, onReconnect };
  const channelKey = channels.join("|");

  useEffect(() => {
    if (!url) return;
    let socket: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let delay = MIN_DELAY_MS;
    let everOpened = false;
    let stopped = false;

    const connect = () => {
      setState(everOpened ? "reconnecting" : "connecting");
      try {
        socket = socketFactory ? socketFactory(url) : new WebSocket(url);
      } catch {
        schedule();
        return;
      }
      socket.onopen = () => {
        delay = MIN_DELAY_MS;
        for (const channel of channelKey ? channelKey.split("|") : []) {
          socket?.send(JSON.stringify({ action: "subscribe", channel }));
        }
        if (everOpened) handlers.current.onReconnect?.();
        everOpened = true;
        setState("open");
      };
      socket.onmessage = (event) => {
        try {
          handlers.current.onMessage(JSON.parse(String(event.data)));
        } catch {
          // ignore a malformed frame; the next one may be fine
        }
      };
      socket.onclose = () => {
        if (!stopped) schedule();
      };
    };

    const schedule = () => {
      setState(everOpened ? "reconnecting" : "unavailable");
      timer = setTimeout(connect, delay);
      delay = Math.min(delay * 2, MAX_DELAY_MS);
    };

    connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      if (socket) {
        socket.onclose = null;
        socket.close();
      }
    };
  }, [url, channelKey, socketFactory]);

  return url ? state : "unavailable";
}
