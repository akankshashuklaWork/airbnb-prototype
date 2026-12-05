import { Gavel, Scale, ShieldAlert, Sparkles, Target, Wallet, FileSearch, type LucideIcon } from "lucide-react";
import { useRef } from "react";
import { StatusPill } from "../ui";
import { AGENTS, normalizeMissingAgents, type Debate } from "../lib/debate";
import { AGENT_TEXT, OUTCOME_TEXT, VOTE_TEXT, agentName, percent, words } from "./labels";
import { RecommendationDecision } from "./RecommendationDecision";
import { WhyNot } from "./WhyNot";
import { ApprovedNextStep, NamedText, PropertyName } from "./RecommendedPlace";

const CARD = "rounded-xl border border-line bg-surface p-4";
// Decorative icon per agent; the agent name next to it carries the meaning.
const AGENT_ICON: Record<string, LucideIcon> = { parser: FileSearch, matcher: Target, risk: ShieldAlert, value: Wallet, auditor: Scale, chair: Gavel };
const H2 = "text-h3 font-semibold";

export function Requirements({ requirements, warnings = [] }: { requirements: Debate["requirements"]; warnings?: string[] }) {
  const chips = Object.entries(requirements ?? {}).filter(([, v]) => v !== null && v !== "" && typeof v !== "object" || Array.isArray(v));
  return (
    <section aria-labelledby="req-h">
      <h2 id="req-h" className={H2}>What we understood</h2>
      {warnings.length > 0 && (
        <div role="alert" className="mt-2 rounded-md border border-line bg-surface-muted p-3 text-small text-ink">
          <ul className="list-disc pl-5">{warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
        </div>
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
          <li key={a} className="flex items-center justify-between gap-3 rounded-xl border border-line px-4 py-3">
            <span className="flex items-center gap-3 text-body font-medium">
              {(() => { const Icon = AGENT_ICON[a] ?? Target; return <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-accent-soft text-accent"><Icon className="size-5" aria-hidden="true" /></span>; })()}
              {AGENT_TEXT[a]}
            </span>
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
                <p className="mt-1 text-small">Prefers <span className="font-medium"><PropertyName propertyId={o.top1} /></span>, {percent(o.confidence)} sure</p>
                {o.reasons.length > 0 && <ul className="mt-2 list-disc pl-5 text-small text-ink-2">{o.reasons.map((r, i) => <li key={i}><NamedText text={words(r)} /></li>)}</ul>}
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
                <p className="mt-1 font-medium"><NamedText text={c.question} /></p>
                <p className="mt-1 text-small text-ink-2">About <PropertyName propertyId={c.subject} />{c.rival && <>, against <PropertyName propertyId={c.rival} /></>}</p>
                {responses.filter((r) => r.challengeId === c.id).map((r) => (
                  <p key={r.agent} className="mt-2 border-l-2 border-line pl-3 text-small"><span className="font-medium">{agentName(r.agent)} answered:</span> <NamedText text={r.answer} /></p>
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
              <li key={v.agent} className="rounded-xl border border-line px-4 py-3 text-small">
                <p><span className="font-medium">{agentName(v.agent)}:</span> {VOTE_TEXT[v.vote] ?? v.vote}{v.chosen && <> → <PropertyName propertyId={v.chosen} /></>}</p>
                <p className="text-ink-2"><NamedText text={v.reason} /></p>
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
    <div className="mt-3"><p className="text-small font-medium">{title}</p><ul className="list-disc pl-5 text-small text-ink-2">{items.map((x, i) => <li key={i}><NamedText text={words(x)} /></li>)}</ul></div>
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function MatchScore({ debate, propertyId }: { debate: Debate; propertyId: string }) {
  const score = debate.opinions.find((opinion) => opinion.agent === "matcher")
    ?.ranking?.find((candidate) => candidate.propertyId === propertyId)?.score;
  return <p className="mt-1 text-small text-ink-2">Matcher score: {typeof score === "number" ? percent(score) : "Not reported"}</p>;
}

function EvidenceFacts({ items }: { items: unknown[] }) {
  if (items.length === 0) return <p className="mt-2 text-small text-ink-2">No measured evidence was provided.</p>;
  return (
    <ul className="mt-2 space-y-2">
      {items.map((item, index) => {
        const fact = isRecord(item) ? words(item.fact) : words(item);
        const source = isRecord(item) && typeof item.source_ref === "string" ? item.source_ref : null;
        return (
          <li key={index} className="rounded-md border border-line bg-surface p-3 text-small">
            <p>{fact}</p>
            {source && <p className="mt-1 text-caption text-ink-3">Source: {source}</p>}
          </li>
        );
      })}
    </ul>
  );
}

export function Verdict({ debate, taskId }: { debate: Debate; taskId?: string }) {
  const heading = useRef<HTMLHeadingElement>(null);
  const { final, explained, approval, taskState } = debate;
  if (!final) return null;
  const auditorVote = debate.votes.find((vote) => vote.agent === "auditor");
  const auditChallenge = debate.challenges.some((challenge) => challenge.kind === "AUDIT");
  const reviewInProgress = !auditorVote && auditChallenge && ["WAITING", "PLANNING", "IN_DEBATE"].includes(taskState ?? "");
  const missingAgents = normalizeMissingAgents(final.missing_agents);
  const auditorMissing = missingAgents.some(({ agent }) => agent === "auditor");
  const evidenceFacts: unknown[] = Array.isArray(explained?.evidence_facts) ? explained.evidence_facts : [];
  return (
    <section aria-labelledby="verdict-h" className="rounded-xl border-2 border-accent p-5 shadow-md sm:p-6">
      <h2 ref={heading} tabIndex={-1} id="verdict-h" className="text-h2 font-semibold">The recommendation</h2>
      <p className="mt-1 text-small text-ink-2">{OUTCOME_TEXT[final.outcome] ?? "Decided"}</p>
      <p className="mt-3 text-h3">{final.recommended_property_id ? <>We recommend <span className="font-semibold"><PropertyName propertyId={final.recommended_property_id} /></span></> : "No place to recommend"}
        <span className="text-body text-ink-2"> · {percent(final.confidence)} confident</span></p>
      {final.recommended_property_id && (
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl bg-accent-soft p-4">
            <p className="flex items-center gap-1.5 text-caption font-medium text-ink-2"><Sparkles className="size-4 text-accent" aria-hidden="true" />Recommended property</p>
            <p className="mt-1 font-semibold"><PropertyName propertyId={final.recommended_property_id} /></p>
            <MatchScore debate={debate} propertyId={final.recommended_property_id} />
          </div>
          <div className="rounded-xl border border-line bg-surface-muted p-4">
            <p className="text-caption font-medium text-ink-2">Alternative comparison</p>
            {final.runner_up_property_id ? (
              <>
                <p className="mt-1 font-semibold"><PropertyName propertyId={final.runner_up_property_id} /></p>
                <MatchScore debate={debate} propertyId={final.runner_up_property_id} />
              </>
            ) : <p className="mt-1 text-small text-ink-2">No alternative property was reported.</p>}
          </div>
        </div>
      )}
      {taskId && final.recommended_property_id && <WhyNot debate={debate} taskId={taskId} />}
      <List title="Why" items={final.rationale ?? []} />
      <List title="Risks" items={final.risks ?? []} />
      <List title="Dissent" items={(final.dissent ?? []).map((d: any) => (d?.agent ? `${agentName(d.agent)}${d.reason ? `: ${d.reason}` : " disagreed"}` : d))} />
      <List title="Limitations" items={final.limitations ?? []} />
      {missingAgents.length > 0 && <List title="Did not answer in time" items={missingAgents.map(({ agent, reason }) => `${agentName(agent)}${reason ? `: ${reason}` : ""}`)} />}
      <section aria-labelledby="fairness-heading" className="mt-4 rounded-md border border-line p-4">
        <h3 id="fairness-heading" className="text-small font-semibold">Fairness review</h3>
        {auditorVote ? (
          <>
            <p className="mt-1 text-small">Auditor vote: {VOTE_TEXT[auditorVote.vote] ?? auditorVote.vote}</p>
            {auditorVote.chosen && <p className="mt-1 text-small text-ink-2">Suggested property: <PropertyName propertyId={auditorVote.chosen} /></p>}
            {auditorVote.reason && <p className="mt-1 text-small text-ink-2"><NamedText text={auditorVote.reason} /></p>}
            <p className="mt-2 text-caption text-ink-3">This is the auditor's recorded vote, not a guarantee of fairness.</p>
          </>
        ) : <p className="mt-1 text-small text-ink-2">{reviewInProgress ? "The auditor's review is in progress." : auditorMissing ? "No fairness result was reported because the auditor did not respond." : "No fairness result was reported for this recommendation."}</p>}
      </section>
      <div className="mt-4 grid gap-3 md:grid-cols-2">
        <section aria-labelledby="evidence-heading" className="min-w-0 break-words rounded-md border border-line p-4">
          <h3 id="evidence-heading" className="text-small font-semibold">Measured evidence</h3>
          {explained ? <EvidenceFacts items={evidenceFacts} /> : <p className="mt-2 text-small text-ink-2">Evidence has not arrived yet.</p>}
        </section>
        <section aria-labelledby="explanation-heading" className="min-w-0 break-words rounded-md bg-surface-muted p-4">
          <h3 id="explanation-heading" className="text-small font-semibold">Generated explanation</h3>
          {explained?.explanation_text ? (
            <p className="mt-2 text-body">{explained.explanation_text}</p>
          ) : <p className="mt-2 text-small text-ink-2">The explanation has not arrived yet.</p>}
          <p className="mt-2 text-caption text-ink-2">This explanation is generated text, not a measured fact.</p>
        </section>
      </div>
      {approval && <p className="mt-4 text-small font-medium">You {approval.decision === "REJECTED" ? "rejected this recommendation" : approval.decision === "EDITED" ? "approved it with changes" : "approved it"}.</p>}
      {approval && approval.decision !== "REJECTED" && final.recommended_property_id && (
        <ApprovedNextStep propertyId={final.recommended_property_id} requirements={debate.requirements} />
      )}
      {taskId && <RecommendationDecision taskId={taskId} debate={debate} onSubmitFocus={() => heading.current?.focus()} />}
    </section>
  );
}
