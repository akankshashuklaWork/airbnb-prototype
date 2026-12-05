import { Link, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useDebateStream } from "../lib/ai";
import { EmptyState, Skeleton } from "../ui";
import { useAnnouncement } from "./announce";
import { AgentRows, Requirements, Rounds, Verdict } from "./DebateView";
import { STATE_TEXT } from "./labels";
import { PlanPanel } from "./PlanPanel";
import { PropertyTitleProvider } from "./RecommendedPlace";

export function TaskPage() {
  const { taskId } = useParams();
  const { session } = useAuth();
  const { debate, state, stop } = useDebateStream(taskId, session?.token);
  const announcement = useAnnouncement(debate);

  if (stop) {
    return (
      <EmptyState
        title={stop === "signin" ? "Please sign in again" : "We can't find that request"}
        description={stop === "signin" ? "Your sign-in is no longer valid." : "It may belong to someone else, or it does not exist."}
        action={<Link className="text-accent underline" to={stop === "signin" ? "/login" : "/assistant"}>{stop === "signin" ? "Log in" : "Ask something new"}</Link>}
      />
    );
  }
  const text = debate.taskState ? STATE_TEXT[debate.taskState] ?? "Working" : "Connecting…";
  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-1">
        <h1 className="text-h1 font-semibold">Your request</h1>
        <p role="status" aria-atomic="false" className="text-body text-ink-2">{text}<span className="sr-only">{announcement && ` ${announcement}`}</span></p>
        {state === "reconnecting" && <p className="text-small text-ink-3">Connection lost. Reconnecting, nothing will be missed…</p>}
      </header>
      {!debate.taskState && state !== "live" ? <Skeleton className="h-40 w-full" /> : (
        <>
          <Requirements requirements={debate.requirements} warnings={debate.warnings} />
          {taskId && <PlanPanel taskId={taskId} />}
          <AgentRows agents={debate.agents} />
          <PropertyTitleProvider>
            <Rounds debate={debate} />
            <Verdict debate={debate} taskId={taskId} />
          </PropertyTitleProvider>
        </>
      )}
      <p><Link className="inline-flex min-h-11 items-center text-small text-accent underline" to="/assistant">Ask something else</Link></p>
    </div>
  );
}
