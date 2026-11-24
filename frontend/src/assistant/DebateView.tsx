import { StatusPill } from "../ui";
import { AGENTS, type Debate } from "../lib/debate";
import { AGENT_TEXT, VOTE_TEXT, agentName, percent, words } from "./labels";

const CARD = "rounded-lg border border-line bg-surface p-4";
const H2 = "text-h3 font-semibold";

export function Requirements({ requirements }: { requirements: Debate["requirements"] }) {
  const chips = Object.entries(requirements ?? {}).filter(([, v]) => v !== null && v !== "" && typeof v !== "object" || Array.isArray(v));
  return (
    <section aria-labelledby="req-h">
      <h2 id="req-h" className={H2}>What we understood</h2>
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
