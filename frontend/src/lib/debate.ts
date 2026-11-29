import type { AgentStatus } from "../ui";

export const AGENTS = ["parser", "matcher", "risk", "value", "auditor", "chair"] as const;
export type Agent = (typeof AGENTS)[number];

export interface StreamMessage {
  seq: number | null;
  type: "debate_message" | "final" | "explained";
  event_type: string;
  agent: string;
  timestamp: string;
  payload: any;
}
export interface StateChange {
  type: "state_change";
  state: string;
  at: string;
  reason?: string | null;
}

export interface RankedProperty { propertyId: string; score: number }
export interface Opinion { agent: string; top1: string; confidence: number; reasons: string[]; ranking?: RankedProperty[]; version?: string; at: string }
export interface MissingAgent { agent: string; reason?: string }
export interface Challenge { id: string; to: string; kind: string; question: string; subject: string; rival?: string; score?: number; at: string }
export interface Response { challengeId: string; agent: string; answer: string; at: string }
export interface Vote { agent: string; vote: "KEEP" | "SWITCH" | "ABSTAIN"; chosen?: string; reason: string; at: string }

export function normalizeMissingAgents(value: unknown): MissingAgent[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((entry: unknown) => {
    if (typeof entry === "string" && entry) return [{ agent: entry }];
    if (typeof entry !== "object" || entry === null || Array.isArray(entry)) return [];
    const missing = entry as Record<string, unknown>;
    if (typeof missing.agent !== "string" || !missing.agent) return [];
    return [{ agent: missing.agent, ...(typeof missing.reason === "string" ? { reason: missing.reason } : {}) }];
  });
}

export interface Debate {
  taskState: string | null;
  history: { state: string; at: string; reason?: string | null }[];
  requirements: Record<string, unknown> | null;
  warnings: string[];
  agents: Record<Agent, AgentStatus>;
  opinions: Opinion[];
  challenges: Challenge[];
  responses: Response[];
  votes: Vote[];
  final: any | null;
  explained: any | null;
  approval: any | null;
}

const time = (m: { timestamp?: string; at?: string }) => Date.parse(m.timestamp ?? m.at ?? "") || 0;
const isAgent = (a: string): a is Agent => (AGENTS as readonly string[]).includes(a);

export function buildDebate(messages: StreamMessage[], changes: StateChange[]): Debate {
  const bySeq = new Map<string, StreamMessage>();
  for (const m of messages) bySeq.set(m.seq === null ? `${m.event_type}@${m.timestamp}` : String(m.seq), m);
  const ordered = [...bySeq.values()].sort((a, b) => time(a) - time(b) || (a.seq ?? 0) - (b.seq ?? 0));
  const history = [...new Map(changes.map((c) => [`${c.state}@${c.at}`, c])).values()].sort((a, b) => time(a) - time(b));

  const d: Debate = {
    taskState: history.at(-1)?.state ?? null, history, requirements: null, warnings: [],
    agents: Object.fromEntries(AGENTS.map((a) => [a, "WAITING"])) as Record<Agent, AgentStatus>,
    opinions: [], challenges: [], responses: [], votes: [], final: null, explained: null, approval: null,
  };
  const pendingChallenges = new Map<Agent, Set<string>>();
  const done = (agent: string) => {
    if (!isAgent(agent)) return;
    d.agents[agent] = pendingChallenges.get(agent)?.size ? "PROCESSING" : "COMPLETED";
  };

  for (const m of ordered) {
    const p = m.payload ?? {};
    const at = m.timestamp;
    switch (m.event_type) {
      case "ai.requests.parsed":
        d.requirements = p.requirements ?? null;
        d.warnings = Array.isArray(p.warnings) ? p.warnings.filter((w: unknown): w is string => typeof w === "string") : [];
        done("parser");
        break;
      case "debate.round.0.opinion":
        d.opinions.push({
          agent: p.agent,
          top1: p.top1,
          confidence: p.confidence,
          reasons: p.reasons ?? [],
          ranking: Array.isArray(p.ranking) ? p.ranking.flatMap((entry: unknown) => {
            if (typeof entry !== "object" || entry === null || Array.isArray(entry)) return [];
            const candidate = entry as Record<string, unknown>;
            return typeof candidate.property_id === "string"
              && typeof candidate.score === "number"
              && Number.isFinite(candidate.score)
              && candidate.score >= 0
              && candidate.score <= 1
              ? [{ propertyId: candidate.property_id, score: candidate.score }]
              : [];
          }) : [],
          version: p.agent_version,
          at,
        });
        done(p.agent); break;
      case "debate.round.1.challenge":
        d.challenges.push({ id: p.challenge_id, to: p.to_agent, kind: p.kind, question: p.question, subject: p.subject_property_id,
          rival: p.rival_property_id, score: p.disagreement?.score, at });
        const recipient = p.to_agent;
        const challengeId = p.challenge_id;
        if (typeof recipient === "string" && isAgent(recipient) && typeof challengeId === "string" && challengeId) {
          const pending = pendingChallenges.get(recipient) ?? new Set<string>();
          pending.add(challengeId);
          pendingChallenges.set(recipient, pending);
          d.agents[recipient] = "PROCESSING";
        }
        break;
      case "debate.round.2.response":
        d.responses.push({ challengeId: p.challenge_id, agent: p.agent, answer: p.answer, at });
        if (typeof p.agent === "string" && isAgent(p.agent) && typeof p.challenge_id === "string") {
          pendingChallenges.get(p.agent)?.delete(p.challenge_id);
        }
        done(p.agent); break;
      case "debate.round.2.vote":
        d.votes.push({ agent: p.agent, vote: p.vote, chosen: p.chosen_property_id, reason: p.reason, at });
        done(p.agent); break;
      case "ai.results.final": d.final = p; done("chair"); break;
      case "ai.results.explained": d.explained = p; break;
      case "ai.results.approval": d.approval = p; break;
    }
  }
  const missing = normalizeMissingAgents(d.final?.missing_agents).map(({ agent }) => agent);
  for (const a of AGENTS) {
    const closed = d.taskState === "TIMED_OUT" || d.taskState === "FAILED";
    if (missing.includes(a)) d.agents[a] = d.taskState === "FAILED" ? "FAILED" : "TIMED_OUT";
    else if ((d.agents[a] === "WAITING" || d.agents[a] === "PROCESSING") && closed) d.agents[a] = d.taskState === "FAILED" ? "FAILED" : "TIMED_OUT";
  }
  return d;
}
