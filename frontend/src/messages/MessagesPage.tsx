import { MessageSquare, Plus, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { post } from "../lib/api";
import { gatewayUrl, useWebSocket } from "../lib/useWebSocket";
import { Button, ErrorState } from "../ui";
import { Conversation } from "./Conversation";
import { dateLabel, useLoad, useThreadLabels, type Thread } from "./data";

function ThreadRow({ thread, ownId, selected }: { thread: Thread; ownId: string; selected: boolean }) {
  const { name, place } = useThreadLabels(thread, ownId);
  return <li><Link to={`/messages/${encodeURIComponent(thread.thread_id)}`} aria-current={selected ? "page" : undefined} className={`flex min-w-0 gap-3 border-b border-line px-4 py-4 transition-colors duration-150 hover:bg-surface-muted ${selected ? "bg-surface-muted" : ""}`}>
    <span aria-hidden="true" className="flex size-12 shrink-0 items-center justify-center rounded-full bg-accent-soft text-h3 font-semibold text-accent">{name.slice(0, 1)}</span>
    <div className="min-w-0 flex-1"><div className="flex items-center justify-between gap-2"><span className="truncate font-semibold">{name}</span>{thread.unread_count > 0 && <span className="rounded-full bg-accent px-2 text-caption font-semibold text-white" aria-label={`${thread.unread_count} unread messages`}>{thread.unread_count}</span>}</div>
      <p className="truncate text-caption text-ink-2">{place}</p><p className="mt-1 truncate text-small text-ink-2">{thread.last_message?.message_text ?? "Say hello"}</p>
      {thread.last_message && <time className="text-caption text-ink-2" dateTime={thread.last_message.timestamp}>{dateLabel(thread.last_message.timestamp)}</time>}
    </div>
  </Link></li>;
}

export function MessagesPage() {
  const { session } = useAuth();
  const { threadId } = useParams();
  const [page, setPage] = useState(1);
  const [inboxVersion, setInboxVersion] = useState(0);
  const [messageVersion, setMessageVersion] = useState(0);
  const refreshInbox = useCallback(() => setInboxVersion(value => value + 1), []);
  const refresh = useCallback(() => { setInboxVersion(value => value + 1); setMessageVersion(value => value + 1); }, []);
  const connection = useWebSocket({ url: session ? gatewayUrl(session.token) : null, channels: session ? [`user:${session.user.id}`] : [], onMessage: frame => { if (frame?.type === "message.new") refresh(); } });
  useEffect(() => { if (connection === "open") refresh(); }, [connection, refresh]);
  useEffect(() => {
    const update = () => { if (document.visibilityState === "visible") refresh(); };
    const timer = setInterval(update, 5000);
    window.addEventListener("focus", update);
    return () => { clearInterval(timer); window.removeEventListener("focus", update); };
  }, [refresh]);
  const load = useCallback((signal: AbortSignal) => session ? post<Thread[]>("/threads/byUser", { user_id: session.user.id, page }, { signal }) : Promise.resolve({ data: [] }), [session?.user.id, page, inboxVersion]);
  const { result, error } = useLoad(load);
  if (!session) return null;
  const total = result?.page?.total ?? result?.data.length ?? 0;
  return <section className="pb-16 md:pb-0">
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3"><div><h1 className="text-h1 font-semibold">Messages</h1><p className="mt-1 text-small text-ink-2">Stay in touch about your stay.</p></div><Link to="/messages/new" className="inline-flex min-h-11 items-center gap-2 rounded-md bg-accent px-5 font-medium text-white hover:bg-accent-hover"><Plus className="size-4" aria-hidden="true" />New conversation</Link></div>
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><p role="status" className="text-small text-ink-2">{connection === "open" ? "Messages update live" : connection === "connecting" ? "Connecting to live messages…" : "Live updates interrupted. Checking for messages automatically."}</p><Button variant="ghost" onClick={refresh}><RefreshCw className="mr-2 inline size-4" aria-hidden="true" />Refresh</Button></div>
    <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-sm md:grid md:grid-cols-[22rem_minmax(0,1fr)]">
      <aside aria-label="Conversations" className={`${threadId ? "hidden md:block" : "block"} min-w-0 md:border-r md:border-line`}>
        <h2 className="border-b border-line px-4 py-4 text-h3 font-semibold">Your conversations</h2>
        {error ? <ErrorState message={error.message} traceId={error.traceId} onRetry={refreshInbox} /> : !result ? <p role="status" className="p-6">Loading conversations…</p> : result.data.length === 0 ? <div className="p-6"><span className="mb-3 flex size-12 items-center justify-center rounded-full bg-accent-soft"><MessageSquare className="size-6 text-accent" aria-hidden="true" /></span><h3 className="font-semibold">No conversations yet</h3><p className="mt-2 text-small text-ink-2">Start a conversation to ask about a stay or coordinate an arrival.</p></div> : <><ul className="max-h-[32rem] overflow-y-auto">{result.data.map(thread => <ThreadRow key={thread.thread_id} thread={thread} ownId={session.user.id} selected={thread.thread_id === threadId} />)}</ul><div className="flex items-center justify-between gap-2 p-3"><Button variant="ghost" disabled={page === 1} onClick={() => setPage(value => value - 1)}>Previous</Button><span className="text-caption">Page {page}</span><Button variant="ghost" disabled={page * 20 >= total} onClick={() => setPage(value => value + 1)}>Next</Button></div></>}
      </aside>
      <div className={`${threadId ? "block" : "hidden md:block"} min-w-0`}>
        {threadId ? <Conversation key={`${session.user.id}:${threadId}`} id={threadId} ownId={session.user.id} revision={messageVersion} onInboxChange={refreshInbox} onRefresh={refresh} /> : <div className="flex min-h-[32rem] flex-col items-center justify-center gap-3 p-8 text-center"><span className="flex size-16 items-center justify-center rounded-full bg-accent-soft"><MessageSquare className="size-8 text-accent" aria-hidden="true" /></span><h2 className="text-h2 font-semibold">A little planning goes a long way</h2><p className="max-w-sm text-ink-2">Choose a conversation to see your messages, or start one about your next stay.</p></div>}
      </div>
    </div>
  </section>;
}
