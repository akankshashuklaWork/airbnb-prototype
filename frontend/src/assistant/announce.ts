/** What a screen reader should hear while the debate runs (US-49, REQ-UI-10).
 *
 *  One short sentence per real change, said through the page's single status line, instead of marking whole sections as
 *  live regions (which would read every long opinion card aloud each time one arrives). Nothing is said for what was
 *  already on the screen: opening the page, or a reconnect that replays old messages, changes nothing and is silent. */
import { useEffect, useRef, useState } from "react";
import { AGENTS, type Debate } from "../lib/debate";
import { AGENT_TEXT, agentName } from "./labels";

const AGENT_NOW: Partial<Record<Debate["agents"][keyof Debate["agents"]], string>> = {
  PROCESSING: "is working",
  COMPLETED: "has finished",
  TIMED_OUT: "timed out",
  FAILED: "failed",
};
const MOST = 3; // more changes than this at once (a long replay) become one sentence, not a list read aloud

export function announcements(previous: Debate | null, next: Debate): string[] {
  if (!previous) return [];
  const said: string[] = [];
  for (const agent of AGENTS) {
    const now = AGENT_NOW[next.agents[agent]];
    if (previous.agents[agent] !== next.agents[agent] && now) said.push(`${AGENT_TEXT[agent]} ${now}.`);
  }
  const seen = new Set(previous.challenges.map((challenge) => challenge.id));
  for (const challenge of next.challenges.filter((item) => !seen.has(item.id))) {
    said.push(`A challenge was raised for ${agentName(challenge.to)}.`);
  }
  if (next.votes.length > previous.votes.length) {
    said.push(`${next.votes.length} ${next.votes.length === 1 ? "vote is" : "votes are"} in.`);
  }
  if (!previous.final && next.final) said.push("The recommendation is ready.");
  if (!previous.approval && next.approval) said.push("Your decision was recorded.");
  return said.length > MOST ? ["The debate has several new updates."] : said;
}

/** The latest announcement. It is kept until something new is said, so the text is not blanked a moment after it is read. */
export function useAnnouncement(debate: Debate): string {
  const previous = useRef<Debate | null>(null);
  const [message, setMessage] = useState("");
  useEffect(() => {
    const said = announcements(previous.current, debate);
    previous.current = debate;
    if (said.length) setMessage(said.join(" "));
  }, [debate]);
  return message;
}
