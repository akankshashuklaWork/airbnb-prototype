import { Sparkles } from "lucide-react";
import { useMemo, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { submitRequest } from "../lib/ai";
import { ApiError } from "../lib/api";
import { Button } from "../ui";

const MIN = 10;
const MAX = 1000;
const isoDate = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
/**
 * Example requests. They carry two nights three weeks from today (written as `YYYY-MM-DD to YYYY-MM-DD`, a form the request
 * parser reads) so an example never goes out of date and never lacks the dates the agents need. Clicking one only fills the
 * box; the guest still presses "Ask the agents".
 */
function examples(now = new Date()): string[] {
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 21);
  const end = new Date(start.getFullYear(), start.getMonth(), start.getDate() + 2);
  const range = `${isoDate(start)} to ${isoDate(end)}`;
  return [
    `Two guests in San Jose, ${range}, under $250, with parking and a kitchen`,
    `Four guests in San Jose, ${range}, under $300, rating 4.5 or better`,
    `A quiet place in San Jose for 2 guests, ${range}, under $180`,
  ];
}

/** Ask in your own words; the answer is a debate you can watch (the task page). */
export function AssistantPage() {
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const box = useRef<HTMLTextAreaElement>(null);
  const samples = useMemo(() => examples(), []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = text.trim();
    if (trimmed.length < MIN) return setError(`Please write at least ${MIN} characters so the agents have something to work with.`);
    setError(null);
    setBusy(true);
    try {
      const { task_id } = await submitRequest(trimmed);
      navigate(`/assistant/${task_id}`);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Something went wrong. Please try again.");
      setBusy(false);
    }
  };

  return (
    <section className="mx-auto flex max-w-2xl flex-col gap-4">
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-accent-soft text-accent"><Sparkles className="size-6" aria-hidden="true" /></span>
      <h1 className="text-h1 font-semibold">Assistant</h1>
      <p className="text-body text-ink-2">Describe the stay you want. A team of agents will each give an opinion, challenge each other and vote, and you can watch it happen.</p>
      <form onSubmit={submit} className="flex flex-col gap-3" noValidate>
        <label htmlFor="ask" className="text-small font-medium">Your request</label>
        <textarea ref={box} id="ask" rows={5} maxLength={MAX} value={text} onChange={(e) => setText(e.target.value)} aria-invalid={error ? true : undefined}
          aria-describedby={error ? "ask-error ask-count" : "ask-count"} placeholder="Two nights in San Jose for two, under $250, with parking and a kitchen, rating 4.5 or better"
          className="min-h-40 rounded-xl border border-line-input bg-surface p-4 text-body text-ink shadow-sm placeholder:text-ink-3" />
        <p id="ask-count" className="text-caption text-ink-3">{text.trim().length} of {MAX} characters</p>
        {error && <p id="ask-error" role="alert" className="text-small font-medium text-danger">{error}</p>}
        <Button type="submit" size="lg" loading={busy} className="self-start">Ask the agents</Button>
      </form>
      <div role="group" aria-label="Example requests" className="mt-2 border-t border-line pt-4">
        <p className="text-small font-medium text-ink-2">Or start from an example</p>
        <ul className="mt-3 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
          {samples.map((example) => (
            <li key={example}>
              <button type="button" onClick={() => { setText(example); setError(null); box.current?.focus(); }}
                className="min-h-11 rounded-full border border-line-input bg-surface px-4 py-2 text-left text-small font-medium text-ink transition-colors duration-150 hover:bg-surface-muted">
                {example}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
