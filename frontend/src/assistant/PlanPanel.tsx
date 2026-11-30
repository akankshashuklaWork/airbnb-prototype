import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, get } from "../lib/api";

interface PlanStep { step_id: number; name: string; agent: string; expected_output: string; status: string }
interface TaskView { trace_id: string; state: string; plan: { plan_id: string; status: string; steps: PlanStep[] } | null }

const FINAL = new Set(["AWAITING_APPROVAL", "COMPLETED", "FAILED", "TIMED_OUT"]);
const STATUS: Record<string, string> = { PENDING: "Waiting", RUNNING: "In progress", DONE: "Done", SKIPPED: "Skipped", FAILED: "Failed" };

export function PlanPanel({ taskId }: { taskId: string }) {
  const [task, setTask] = useState<TaskView | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      try {
        const { data } = await get<TaskView>(`/ai/tasks/${encodeURIComponent(taskId)}`);
        if (!active) return;
        setTask(data);
        setError(null);
        if (!FINAL.has(data.state)) timer = setTimeout(load, 2000);
      } catch (cause) {
        if (active) setError(cause instanceof ApiError ? cause : new ApiError(0, "UNKNOWN", "Could not load the plan."));
      }
    };
    void load();
    return () => { active = false; clearTimeout(timer); };
  }, [taskId]);
  if (error) return <p className="text-small text-ink-2">The plan is not available right now.</p>;
  if (!task) return null;
  return <section aria-labelledby="plan-heading" className="rounded-lg border border-line p-5">
    <h2 id="plan-heading" className="text-h3 font-semibold">How the assistant planned this</h2>
    <p className="mt-1 break-all text-small text-ink-2">Trace ID: <Link className="inline-flex min-h-11 max-w-full items-center text-accent underline" to={`/ops/trace/${encodeURIComponent(task.trace_id)}`}>{task.trace_id}</Link></p>
    {!task.plan ? <p className="mt-3 text-small text-ink-2">The plan appears once the request has been read.</p> : <>
      <p className="mt-1 break-all text-small text-ink-2">Plan ID: {task.plan.plan_id}</p>
      <ol className="mt-3 space-y-2">{task.plan.steps.map(step => <li key={step.step_id} className="flex flex-wrap justify-between gap-2 text-small">
        <span>{step.step_id}. {step.name} <span className="text-ink-2">({step.agent})</span></span>
        <span className="font-medium">{STATUS[step.status] ?? step.status}</span>
      </li>)}</ol>
    </>}
  </section>;
}
