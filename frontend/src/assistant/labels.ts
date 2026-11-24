/** Plain words for what the AI service sends as codes: no raw status or outcome is ever shown (REQ-UI-10). */
export const STATE_TEXT: Record<string, string> = {
  WAITING: "Waiting to start", PLANNING: "Reading your request", IN_DEBATE: "The agents are debating",
  AWAITING_APPROVAL: "A recommendation is ready", COMPLETED: "Decided", FAILED: "This request could not finish",
  TIMED_OUT: "This request took too long",
};
export const OUTCOME_TEXT: Record<string, string> = {
  CONSENSUS: "The agents agreed", RESOLVED_BY_RULE: "Decided by the written rule after a disagreement",
  DEADLOCK_FORCED: "The agents could not agree, so the rule picked one", PARTIAL: "A partial result: an agent was missing",
  NO_MATCH: "No suitable place was found",
};
export const AGENT_TEXT = {
  parser: "Request reader", matcher: "Matcher", risk: "Risk checker", value: "Value analyst", auditor: "Fairness auditor", chair: "Chair",
} as const;
export const VOTE_TEXT = { KEEP: "Keep the leader", SWITCH: "Switch", ABSTAIN: "Abstain" } as const;
export const agentName = (a: string) => (AGENT_TEXT as Record<string, string>)[a] ?? a;
export const percent = (x: unknown) => (typeof x === "number" ? `${Math.round(x * 100)}%` : "–");
/** A list item from the service may be a sentence or a small object; show the words either way. */
export const words = (x: unknown): string =>
  typeof x === "string" ? x : x && typeof x === "object" ? Object.values(x as object).filter((v) => typeof v === "string").join(": ") : String(x);
