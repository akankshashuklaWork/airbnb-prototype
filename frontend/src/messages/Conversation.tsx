import { ArrowLeft, Send } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { post } from "../lib/api";
import { Button, ErrorState } from "../ui";
import { dateLabel, mergeMessages, problem, useLoad, useThreadLabels, type Message, type Thread } from "./data";
import { uuid } from "../lib/uuid";

export function Conversation({ id, ownId, revision, onInboxChange, onRefresh }: { id: string; ownId: string; revision: number; onInboxChange: () => void; onRefresh: () => void }) {
  const load = useCallback((signal: AbortSignal) => post<Thread>("/threads/get", { thread_id: id }, { signal }), [id, revision]);
  const { result, error } = useLoad(load);
  if (error && (!result || error.status === 403 || error.status === 404)) return <ErrorState message={error.message} traceId={error.traceId} onRetry={onRefresh} />;
  if (!result) return <p role="status" className="p-6">Loading conversation…</p>;
  return <>{error && <p role="alert" className="px-4 py-2 text-small text-danger">{error.message}</p>}<Chat thread={result.data} ownId={ownId} revision={revision} onInboxChange={onInboxChange} onRefresh={onRefresh} /></>;
}

function Chat({ thread, ownId, revision, onInboxChange, onRefresh }: { thread: Thread; ownId: string; revision: number; onInboxChange: () => void; onRefresh: () => void }) {
  const { name, place } = useThreadLabels(thread, ownId);
  const [{ rows, more }, setHistory] = useState<{ rows: Message[]; more: boolean }>({ rows: [], more: false });
  const [loaded, setLoaded] = useState(false);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const attempt = useRef<{ text: string; key: string } | null>(null);
  const inFlight = useRef(false);
  const history = useRef<HTMLDivElement>(null);
  const nearBottom = useRef(true);
  const olderRequest = useRef<AbortController | null>(null);
  useEffect(() => () => olderRequest.current?.abort(), []);
  useEffect(() => {
    const controller = new AbortController();
    post<Message[]>("/messages/list", { thread_id: thread.thread_id }, { signal: controller.signal }).then(({ data }) => {
      if (controller.signal.aborted) return;
      setHistory(current => {
        const ids = new Set(data.map(row => row.message_id));
        const overlaps = current.rows.some(row => ids.has(row.message_id));
        return { rows: mergeMessages(overlaps ? current.rows : [], data), more: overlaps ? current.more : data.length === 50 };
      });
      setLoaded(true);
      setHistoryError(null);
      onInboxChange();
    }).catch(error => { if (!controller.signal.aborted) setHistoryError(problem(error).message); });
    return () => controller.abort();
  }, [thread.thread_id, revision, onInboxChange]);
  useEffect(() => {
    if (nearBottom.current && history.current) history.current.scrollTop = history.current.scrollHeight;
  }, [rows]);

  const older = async () => {
    if (!rows.length || loadingOlder) return;
    const controller = new AbortController();
    olderRequest.current = controller;
    setLoadingOlder(true);
    const element = history.current;
    const height = element?.scrollHeight ?? 0;
    nearBottom.current = false;
    try {
      const { data } = await post<Message[]>("/messages/list", { thread_id: thread.thread_id, before: rows[0].timestamp }, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setHistory(current => ({ rows: mergeMessages(current.rows, data), more: data.length === 50 }));
      setHistoryError(null);
      onInboxChange();
      requestAnimationFrame(() => { if (element) element.scrollTop += element.scrollHeight - height; });
    } catch (error) { if (!controller.signal.aborted) setHistoryError(problem(error).message); }
    finally { if (!controller.signal.aborted) setLoadingOlder(false); }
  };
  const send = async (event: FormEvent) => {
    event.preventDefault();
    const text = draft.trim();
    if (!text || inFlight.current) return;
    inFlight.current = true;
    setSending(true);
    setSendError(null);
    if (attempt.current?.text !== text) attempt.current = { text, key: uuid() };
    try {
      const { data } = await post<Message>("/messages/send", { thread_id: thread.thread_id, message_text: text, client_message_id: attempt.current.key });
      nearBottom.current = true;
      setHistory(current => ({ ...current, rows: mergeMessages(current.rows, [data]) }));
      setDraft("");
      attempt.current = null;
      onInboxChange();
    } catch (error) { setSendError(`Message wasn't confirmed. ${problem(error).message}`); }
    finally { inFlight.current = false; setSending(false); }
  };
  return <section aria-label={`Conversation with ${name}`} className="flex h-[calc(100dvh-17rem)] min-h-[26rem] flex-col md:h-[38rem]">
    <header className="flex shrink-0 items-center gap-3 border-b border-line p-4 md:px-6">
      <Link to="/messages" aria-label="Back to messages" className="flex min-h-11 min-w-11 items-center justify-center rounded-md hover:bg-surface-muted md:hidden"><ArrowLeft className="size-5" aria-hidden="true" /></Link>
      <span aria-hidden="true" className="flex size-11 shrink-0 items-center justify-center rounded-full bg-accent-soft text-h3 font-semibold text-accent">{name.slice(0, 1)}</span>
      <div className="min-w-0"><h2 className="break-words text-h3 font-semibold">{name}</h2><p className="break-words text-small text-ink-2">{place}</p></div>
    </header>
    <div ref={history} tabIndex={0} role="log" aria-label="Conversation history" aria-live="polite" aria-relevant="additions" onScroll={() => { const el = history.current; if (el) nearBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 70; }} className="flex-1 overflow-y-auto overscroll-contain p-4 md:p-6">
      {historyError && <div role="alert" className="mb-4 text-small text-danger">{historyError} <Button variant="secondary" onClick={onRefresh}>Reload messages</Button></div>}
      {!loaded && !historyError && <p role="status">Loading messages…</p>}
      {more && <div className="mb-5 text-center"><Button variant="ghost" loading={loadingOlder} onClick={older}>Earlier messages</Button></div>}
      {loaded && rows.length === 0 && <p className="py-12 text-center text-ink-2">Start the conversation. Ask a question or share your arrival plans.</p>}
      <ol className="flex flex-col gap-4">
        {rows.map(row => {
          const own = row.sender_id === ownId;
          return <li key={row.message_id} className={`flex flex-col ${own ? "items-end" : "items-start"}`}>
            <p className={`max-w-[88%] whitespace-pre-wrap break-words rounded-2xl px-4 py-3 text-body [overflow-wrap:anywhere] ${own ? "rounded-br-md bg-accent text-white" : "rounded-bl-md bg-surface-muted text-ink"}`}>{row.message_text}</p>
            <p className="mt-1 flex flex-wrap gap-2 text-caption text-ink-2"><span className="sr-only">{own ? "You" : name}, </span><time dateTime={row.timestamp}>{dateLabel(row.timestamp)}</time>{own && <span>{({ SENT: "Sent", DELIVERED: "Delivered", READ: "Read" })[row.delivery_status]}</span>}</p>
          </li>;
        })}
      </ol>
    </div>
    <form onSubmit={send} className="shrink-0 border-t border-line p-4 md:px-6">
      <label htmlFor="message-draft" className="mb-1.5 block text-small font-medium">Your message</label>
      <textarea id="message-draft" rows={2} maxLength={4000} disabled={sending} value={draft} onChange={event => { setDraft(event.target.value); setSendError(null); }} aria-describedby={sendError ? "message-send-error message-limit" : "message-limit"} className="block w-full resize-y rounded-2xl border border-line-input bg-surface px-4 py-3 text-body caret-accent disabled:opacity-60" />
      {sendError && <p id="message-send-error" role="alert" className="mt-2 text-small text-danger">{sendError}</p>}
      <div className="mt-3 flex items-center justify-between gap-3"><p id="message-limit" className="text-caption tabular-nums text-ink-2">{draft.length.toLocaleString()} / 4,000</p><Button type="submit" className="rounded-full" loading={sending} disabled={!draft.trim() || !loaded} aria-label={sendError ? "Retry message" : "Send message"}><Send className="mr-2 inline size-4" aria-hidden="true" />{sendError ? "Retry message" : "Send message"}</Button></div>
    </form>
  </section>;
}
