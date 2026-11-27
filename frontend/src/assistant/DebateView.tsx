import { StatusPill } from "../ui";
import { AGENTS, type Debate } from "../lib/debate";
import { AGENT_TEXT, OUTCOME_TEXT, VOTE_TEXT, agentName, percent, words } from "./labels";

const CARD = "rounded-lg border border-line bg-surface p-4";
const H2 = "text-h3 font-semibold";

export function Requirements({ requirements, warnings = [] }: { requirements: Debate["requirements"]; warnings?: string[] }) {
  const chips = Object.entries(requirements ?? {}).filter(([, v]) => v !== null && v !== "" && typeof v !== "object" || Array.isArray(v));
  return (
    <section aria-labelledby="req-h">
      <h2 id="req-h" className={H2}>What we understood</h2>
      {warnings.length > 0 && (
        <ul role="alert" className="mt-2 list-disc rounded-md border border-line bg-surface-muted p-3 pl-8 text-small text-ink">
          {warnings.map((warning) => <li key={warning}>{warning}</li>)}
        </ul>
      )}
      {chips.length === 0 ? (
        <p className="mt-2 text-small text-ink-2">Nothing yet.</p>
      ) : (
        <ul className="mt-2 flex flex-wrap gap-2">
          {chips.map(([k, v]) => (
            <li key={k} className="rounded-full bg-accent-soft px-3 py-1 text-small text-ink">
              <span className="font-medium">{k.replace(/_/g, " ")}:</span> {Array.isArray(v) ? v.join(", ") : String(v)}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function AgentRows({ agents }: { agents: Debate["agents"] }) {
  return (
    <section aria-labelledby="agents-h">
      <h2 id="agents-h" className={H2}>The agents</h2>
      <ul className="mt-2 grid gap-2 sm:grid-cols-2">
        {AGENTS.map((a) => (
          <li key={a} className="flex items-center justify-between gap-3 rounded-lg border border-line px-4 py-2">
            <span className="text-body font-medium">{AGENT_TEXT[a]}</span>
            <StatusPill kind="agent" status={agents[a]} />
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Rounds({ debate }: { debate: Debate }) {
  const { opinions, challenges, responses, votes } = debate;
  return (
    <div className="flex flex-col gap-6">
      <section aria-labelledby="r0-h">
        <h2 id="r0-h" className={H2}>Round 1: first opinions</h2>
        {opinions.length === 0 ? <p className="mt-2 text-small text-ink-2">No opinions yet.</p> : (
          <ul className="mt-2 grid gap-3 md:grid-cols-3">
            {opinions.map((o) => (
              <li key={o.agent} className={CARD}>
                <p className="font-medium">{agentName(o.agent)}</p>
                <p className="mt-1 text-small">Prefers <span className="font-medium">{o.top1}</span>, {percent(o.confidence)} sure</p>
                {o.reasons.length > 0 && <ul className="mt-2 list-disc pl-5 text-small text-ink-2">{o.reasons.map((r, i) => <li key={i}>{words(r)}</li>)}</ul>}
              </li>
            ))}
          </ul>
        )}
      </section>
      <section aria-labelledby="r1-h">
        <h2 id="r1-h" className={H2}>Round 2: challenges</h2>
        {challenges.length === 0 ? <p className="mt-2 text-small text-ink-2">No challenges yet.</p> : (
          <ul className="mt-2 flex flex-col gap-3">
            {challenges.map((c) => (
              <li key={c.id} className={CARD}>
                <p className="text-small text-ink-2">{c.kind === "AUDIT" ? "Fairness check" : "Disagreement"} · to {agentName(c.to)}{typeof c.score === "number" ? ` · disagreement ${percent(c.score)}` : ""}</p>
                <p className="mt-1 font-medium">{c.question}</p>
                <p className="mt-1 text-small text-ink-2">About {c.subject}{c.rival ? `, against ${c.rival}` : ""}</p>
                {responses.filter((r) => r.challengeId === c.id).map((r) => (
                  <p key={r.agent} className="mt-2 border-l-2 border-line pl-3 text-small"><span className="font-medium">{agentName(r.agent)} answered:</span> {r.answer}</p>
                ))}
              </li>
            ))}
          </ul>
        )}
      </section>
      <section aria-labelledby="r2-h">
        <h2 id="r2-h" className={H2}>Round 3: votes</h2>
        {votes.length === 0 ? <p className="mt-2 text-small text-ink-2">No votes yet.</p> : (
          <ul className="mt-2 grid gap-2 sm:grid-cols-2">
            {votes.map((v) => (
              <li key={v.agent} className="rounded-lg border border-line px-4 py-2 text-small">
                <p><span className="font-medium">{agentName(v.agent)}:</span> {VOTE_TEXT[v.vote] ?? v.vote}{v.chosen ? ` → ${v.chosen}` : ""}</p>
                <p className="text-ink-2">{v.reason}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function List({ title, items }: { title: string; items: unknown[] }) {
  return items.length === 0 ? null : (
    <div className="mt-3"><p className="text-small font-medium">{title}</p><ul className="list-disc pl-5 text-small text-ink-2">{items.map((x, i) => <li key={i}>{words(x)}</li>)}</ul></div>
  );
}

/** The chair's result. Measured facts and the generated explanation are kept apart (REQ-UI-08). */
export function Verdict({ debate }: { debate: Debate }) {
  const { final, explained, approval, taskState } = debate;
  if (!final) return null;
  return (
    <section aria-labelledby="verdict-h" className="rounded-lg border-2 border-accent p-5">
      <h2 id="verdict-h" className="text-h2 font-semibold">The recommendation</h2>
      <p className="mt-1 text-small text-ink-2">{OUTCOME_TEXT[final.outcome] ?? "Decided"}</p>
      <p className="mt-3 text-h3">{final.recommended_property_id ? <>We recommend <span className="font-semibold">{final.recommended_property_id}</span></> : "No place to recommend"}
        <span className="text-body text-ink-2"> · {percent(final.confidence)} confident</span></p>
      {final.runner_up_property_id && <p className="text-small text-ink-2">Runner-up: {final.runner_up_property_id}</p>}
      <List title="Why" items={final.rationale ?? []} />
      <List title="Risks" items={final.risks ?? []} />
      <List title="Dissent" items={(final.dissent ?? []).map((d: any) => (d?.agent ? `${agentName(d.agent)}${d.reason ? `: ${d.reason}` : " disagreed"}` : d))} />
      <List title="Limitations" items={final.limitations ?? []} />
      {(final.missing_agents ?? []).length > 0 && <List title="Did not answer in time" items={final.missing_agents.map(agentName)} />}
      {explained && (
        <div className="mt-4 rounded-md bg-surface-muted p-4">
          <p className="text-small font-medium">Explanation <span className="font-normal text-ink-3">(written for you, not a measurement)</span></p>
          <p className="mt-1 text-body">{explained.explanation_text}</p>
          {(explained.evidence_facts ?? []).length > 0 && <List title="Measured evidence" items={explained.evidence_facts.map((f: any) => f.fact ?? f)} />}
        </div>
      )}
      {approval ? (
        <p className="mt-4 text-small font-medium">You {approval.decision === "REJECTED" ? "rejected this recommendation" : approval.decision === "EDITED" ? "approved it with changes" : "approved it"}.</p>
      ) : taskState === "AWAITING_APPROVAL" ? (
        <p className="mt-4 text-small text-ink-2">Approving, editing or rejecting this recommendation is the next screen to be built.</p>
      ) : null}
    </section>
  );
}
