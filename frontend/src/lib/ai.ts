import { useEffect, useMemo, useRef, useState } from "react";
import { post } from "./api";
import { buildDebate, type Debate, type StateChange, type StreamMessage } from "./debate";

/** The guest's question goes in; the answer is a task that the stream then fills (POST /ai/requests). */
export async function submitRequest(requestText: string): Promise<{ task_id: string; state: string }> {
  const key = `ask-${crypto.randomUUID()}`; // a retry of this same call would reuse it; a new question gets a new one
  return (await post<{ task_id: string; state: string }>("/ai/requests", { request_text: requestText.trim() }, { idempotencyKey: key })).data;
}

export type StreamState = "connecting" | "live" | "reconnecting" | "closed";
/** Why a stream was closed for good: the sign-in is no good, or the task is not this guest's. */
export type StreamStop = "signin" | "notfound" | null;

const MIN_DELAY_MS = 1000;
const MAX_DELAY_MS = 15000;
const origin = () => import.meta.env.VITE_AI_WS_URL ?? `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}`;

/** Follows one task live. A reconnect makes the server replay everything stored, so nothing is missed and repeats are
 *  dropped by `buildDebate`. Close code 4401 or 4404 means do not retry (WS /ai/tasks/{id}/stream, close codes). */
export function useDebateStream(taskId: string | undefined, token: string | undefined, socketFactory?: (url: string) => WebSocket) {
  const [messages, setMessages] = useState<StreamMessage[]>([]);
  const [changes, setChanges] = useState<StateChange[]>([]);
  const [state, setState] = useState<StreamState>("connecting");
  const [stop, setStop] = useState<StreamStop>(null);
  const factory = useRef(socketFactory);
  factory.current = socketFactory;

  useEffect(() => {
    if (!taskId || !token) return;
    setMessages([]); setChanges([]); setStop(null);
    let socket: WebSocket | undefined;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let delay = MIN_DELAY_MS;
    let ended = false;
    let opened = false;
    const url = `${origin()}/ai/tasks/${encodeURIComponent(taskId)}/stream?token=${encodeURIComponent(token)}`;

    const connect = () => {
      setState(opened ? "reconnecting" : "connecting");
      socket = factory.current ? factory.current(url) : new WebSocket(url);
      socket.onopen = () => { opened = true; delay = MIN_DELAY_MS; setState("live"); };
      socket.onmessage = (event) => {
        let m: any;
        try { m = JSON.parse(String(event.data)); } catch { return; }
        if (m?.type === "state_change") setChanges((c) => (c.some((y) => y.state === m.state && y.at === m.at) ? c : [...c, m]));
        else if (m?.type === "debate_message" || m?.type === "final" || m?.type === "explained")
          setMessages((x) => (m.seq !== null && x.some((y) => y.seq === m.seq) ? x : [...x, m])); // a replay repeats what we hold
        // "ping" and "error" need no screen; an error is followed by a close and the reconnect below
      };
      socket.onclose = (event) => {
        if (ended) return;
        if (event.code === 4401 || event.code === 4404) { ended = true; setStop(event.code === 4401 ? "signin" : "notfound"); setState("closed"); return; }
        setState("reconnecting");
        timer = setTimeout(connect, delay);
        delay = Math.min(delay * 2, MAX_DELAY_MS);
      };
    };
    connect();
    return () => { ended = true; clearTimeout(timer); socket?.close(); };
  }, [taskId, token]);

  const debate: Debate = useMemo(() => buildDebate(messages, changes), [messages, changes]);
  return { debate, state, stop };
}
