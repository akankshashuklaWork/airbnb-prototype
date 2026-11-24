import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { submitRequest } from "../lib/ai";
import { ApiError } from "../lib/api";
import { Button } from "../ui";

const MIN = 10;
const MAX = 1000;

/** Ask in your own words; the answer is a debate you can watch (the task page). */
export function AssistantPage() {
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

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
      <h1 className="text-h1 font-semibold">Assistant</h1>
      <p className="text-body text-ink-2">Describe the stay you want. A team of agents will each give an opinion, challenge each other and vote, and you can watch it happen.</p>
      <form onSubmit={submit} className="flex flex-col gap-3" noValidate>
        <label htmlFor="ask" className="text-small font-medium">Your request</label>
        <textarea id="ask" rows={5} maxLength={MAX} value={text} onChange={(e) => setText(e.target.value)} aria-invalid={error ? true : undefined}
          aria-describedby={error ? "ask-error ask-count" : "ask-count"} placeholder="Two nights in San Jose for two, under $250, with parking and a kitchen, rating 4.5 or better"
          className="rounded-md border border-line-input bg-surface p-3 text-body text-ink placeholder:text-ink-3" />
        <p id="ask-count" className="text-caption text-ink-3">{text.trim().length} of {MAX} characters</p>
        {error && <p id="ask-error" role="alert" className="text-small font-medium text-danger">{error}</p>}
        <Button type="submit" loading={busy} className="self-start">Ask the agents</Button>
      </form>
    </section>
  );
}
