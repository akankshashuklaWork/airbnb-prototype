import { ArrowLeft } from "lucide-react";
import { useCallback, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { post } from "../lib/api";
import { Button, ErrorState, TextField } from "../ui";
import { problem, useLoad, type Thread } from "./data";

interface Contact { guest_id?: string; first_name?: string; last_name?: string; property_id?: string; title?: string; city?: string; location?: string }
export function NewConversation() {
  const { session } = useAuth();
  const navigate = useNavigate();
  const guest = session?.user.role === "guest";
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [opening, setOpening] = useState<string | null>(null);
  const [openError, setOpenError] = useState<string | null>(null);
  const load = useCallback((signal: AbortSignal) => post<Contact[]>(guest ? "/properties/search" : "/guests/search", { page, page_size: 20, ...(query ? { [guest ? "city" : "q"]: query } : {}) }, { signal }), [guest, query, page, retry]);
  const { result, error } = useLoad(load);
  if (!session) return null;
  const search = (event: FormEvent) => { event.preventDefault(); setPage(1); setQuery(input.trim()); setRetry(value => value + 1); };
  const open = async (contact: Contact) => {
    if (opening) return;
    setOpening(contact.property_id ?? contact.guest_id ?? "");
    setOpenError(null);
    try {
      const participant = guest ? (await post<{ host_id: string }>("/properties/get", { property_id: contact.property_id })).data.host_id : contact.guest_id;
      const { data } = await post<Thread>("/threads/open", { participant_id: participant, ...(guest ? { property_id: contact.property_id } : {}) });
      navigate(`/messages/${encodeURIComponent(data.thread_id)}`);
    } catch (error) { setOpenError(problem(error).message); }
    finally { setOpening(null); }
  };
  return <section className="mx-auto max-w-2xl pb-16">
    <Link to="/messages" className="mb-5 inline-flex min-h-11 items-center gap-2 rounded-md text-accent hover:underline"><ArrowLeft className="size-4" aria-hidden="true" />Back to messages</Link>
    <h1 className="text-h1 font-semibold">New conversation</h1><p className="mt-2 text-ink-2">{guest ? "Choose a place to message its host." : "Find a guest to coordinate their stay."}</p>
    <form onSubmit={search} className="mt-6 flex items-end gap-3"><TextField className="min-w-0 flex-1" label={guest ? "City (optional)" : "Guest name"} maxLength={80} value={input} onChange={event => setInput(event.target.value)} /><Button type="submit">Search</Button></form>
    {openError && <p role="alert" className="mt-4 text-danger">{openError}</p>}
    {error ? <ErrorState className="mt-6" message={error.message} traceId={error.traceId} onRetry={() => setRetry(value => value + 1)} /> : !result ? <p className="mt-6" role="status">Loading contacts…</p> : <>
      {result.data.length === 0 ? <p className="py-10 text-ink-2">{guest ? "No places found. Try another city." : "No guests found. Try another name."}</p> : <ul className="mt-6 grid gap-3">{result.data.map(contact => <li key={contact.property_id ?? contact.guest_id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface p-4 shadow-sm"><div className="flex min-w-0 items-center gap-3"><span aria-hidden="true" className="flex size-11 shrink-0 items-center justify-center rounded-full bg-accent-soft font-semibold text-accent">{(contact.title ?? contact.first_name ?? "?").slice(0, 1)}</span><div className="min-w-0"><h2 className="break-words font-semibold">{contact.title ?? [contact.first_name, contact.last_name].filter(Boolean).join(" ")}</h2><p className="text-small text-ink-2">{contact.city ?? contact.location}</p></div></div><Button variant="secondary" disabled={opening !== null} onClick={() => open(contact)}>{opening === (contact.property_id ?? contact.guest_id) ? "Opening…" : guest ? "Message host" : "Message guest"}</Button></li>)}</ul>}
      <div className="mt-4 flex items-center justify-between"><Button variant="ghost" disabled={page === 1 || opening !== null} onClick={() => setPage(value => value - 1)}>Previous</Button><span className="text-small">Page {page}</span><Button variant="ghost" disabled={page * 20 >= (result.page?.total ?? result.data.length) || opening !== null} onClick={() => setPage(value => value + 1)}>Next</Button></div>
    </>}
  </section>;
}
