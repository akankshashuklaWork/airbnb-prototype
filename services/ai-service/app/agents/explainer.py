"""US-29 explainer: turns the chair's final result into a plain-language explanation that cites only stored evidence.

Order of work (ADR: LLM, template fallback):
  1. build_facts: deterministic facts, each with a source_ref, from the stored pool and the stored debate messages;
  2. the template always produces a text made only of those facts;
  3. if a local model is configured it may write a nicer text from the same facts, but only if grounding.check_grounded
     finds nothing invented in it; otherwise the template text is published.
The harness checks the published message again (validation.check_output), whoever wrote it.
"""
from __future__ import annotations

import re
from typing import Any, Protocol

import httpx
from platform_kit import PermanentError, TransientError

from ..harness.runner import Context, Output, pool_id_for_task
from .evidence import DebateHistoryReader
from .grounding import check_grounded
from .pool_access import PoolReader

OPINION_AGENTS = ("matcher", "value", "risk")
STATUS_WORDS = {"CLEAR": "No concern", "FLAGGED": "Flagged", "INSUFFICIENT_DATA": "Not enough data"}


class ExplanationWriter(Protocol):
    model: str

    def write(self, facts: list[dict[str, str]]) -> str: ...


class ExplanationWriterUnavailable(Exception):
    pass


def money(value: Any) -> str:
    number = float(value)
    return f"${number:,.0f}" if number == int(number) else f"${number:,.2f}"


def plain(value: Any) -> str:
    return str(value).replace("_", " ")


def ordinal_place(rank: int, size: int) -> str:
    return f"number {rank} of {size}"


def title_of(pool_items: dict[str, dict[str, Any]], property_id: str) -> str:
    item = pool_items.get(property_id) or {}
    title = item.get("title")
    return title.strip() if isinstance(title, str) and title.strip() else property_id


def replace_ids(text: str, pool_items: dict[str, dict[str, Any]]) -> str:
    """Show people the property name, not its id, in a sentence taken from the chair or an agent."""
    for property_id in sorted(pool_items, key=len, reverse=True):
        text = text.replace(property_id, f"“{title_of(pool_items, property_id)}”")
    return text


def fact(section: str, text: str, ref: str) -> dict[str, str]:
    return {"section": section, "fact": text.strip(), "source_ref": ref}


def build_facts(final: dict[str, Any], pool: dict[str, Any], messages: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Facts in reading order. Every number and name comes from the stored data; nothing is computed or guessed."""
    pool_id = pool.get("pool_id", "unknown")
    items = {p["property_id"]: p for p in pool.get("properties", []) if isinstance(p, dict) and p.get("property_id")}
    winner_id = final.get("recommended_property_id")
    if winner_id is None and final.get("outcome") == "NO_MATCH":
        task_ref = f"final:{final.get('task_id')}"
        facts = [fact("why", "No stay in the candidate pool matched your request.", f"{task_ref}/outcome")]
        for limitation in final.get("limitations", []):
            if isinstance(limitation, str) and limitation.strip():
                facts.append(fact("risks", limitation, f"{task_ref}/limitations"))
        return facts
    if winner_id not in items:
        raise PermanentError("the recommended property is not in the stored pool")
    winner = items[winner_id]
    name = f"“{title_of(items, winner_id)}”"
    requirements = pool.get("requirements") if isinstance(pool.get("requirements"), dict) else {}
    ref = f"pool:{pool_id}/{winner_id}"
    facts = [fact("why", f"The recommended stay is {name} in {winner.get('city')}.", ref)]
    if winner.get("nightly_price") is not None:
        facts.append(fact("why", f"It costs {money(winner['nightly_price'])} per night.", f"{ref}/nightly_price"))
    budget = requirements.get("max_price_per_night")
    if budget is not None and winner.get("nightly_price") is not None:
        within = float(winner["nightly_price"]) <= float(budget)
        facts.append(fact("why", f"That is {'within' if within else 'over'} your budget of {money(budget)} per night.",
                          f"pool:{pool_id}/requirements/max_price_per_night"))
    if winner.get("rating") is not None and winner.get("review_count"):
        facts.append(fact("why", f"It is rated {winner['rating']} out of 5 from {winner['review_count']} reviews.",
                          f"{ref}/rating"))
    if winner.get("capacity") is not None:
        facts.append(fact("why", f"It sleeps up to {winner['capacity']} guests.", f"{ref}/capacity"))
    wanted = [a for a in requirements.get("required_amenities", []) if isinstance(a, str)]
    have = {a for a in winner.get("amenities", []) if isinstance(a, str)}
    present = [a for a in wanted if a in have]
    if present:
        facts.append(fact("why", f"It offers the amenities you asked for: {', '.join(plain(a) for a in present)}.",
                          f"{ref}/amenities"))
    opinions = {m["payload"]["agent"]: (m, m["payload"]) for m in messages
                if m.get("event_type") == "debate.round.0.opinion" and isinstance(m.get("payload"), dict)
                and m["payload"].get("agent") in OPINION_AGENTS}
    for agent in OPINION_AGENTS:
        if agent not in opinions:
            continue
        message, opinion = opinions[agent]
        ranking = [r for r in opinion.get("ranking", []) if isinstance(r, dict)]
        order = [r.get("property_id") for r in ranking]
        message_ref = f"message:{message.get('idempotency_key') or 'debate.round.0.opinion:' + agent}"
        if winner_id in order:
            row = ranking[order.index(winner_id)]
            place = ordinal_place(order.index(winner_id) + 1, len(order))
            facts.append(fact("debate", f"The {agent} agent placed it {place} with a score of {row.get('score')}.",
                              message_ref))
        else:
            facts.append(fact("debate", f"The {agent} agent did not rank it in its top {len(order)}.", message_ref))
    tally = final.get("vote_tally") if isinstance(final.get("vote_tally"), dict) else {}
    if {"KEEP", "SWITCH", "ABSTAIN"} <= set(tally):
        facts.append(fact("debate", f"The final votes were keep {tally['KEEP']}, switch {tally['SWITCH']} and "
                          f"abstain {tally['ABSTAIN']}.", f"final:{final.get('task_id')}/vote_tally"))
    rule = final.get("decision_rule_applied")
    if isinstance(rule, str) and rule.strip():
        facts.append(fact("debate", replace_ids(rule, items), f"final:{final.get('task_id')}/decision_rule_applied"))
    for row in final.get("dissent", []):
        if isinstance(row, dict) and row.get("vote") == "SWITCH" and isinstance(row.get("reason"), str):
            facts.append(fact("debate", f"The {row.get('agent')} agent disagreed: {replace_ids(row['reason'], items)}",
                              f"final:{final.get('task_id')}/dissent"))
    runner_up = final.get("runner_up_property_id")
    if runner_up in items and runner_up != winner_id:
        other = items[runner_up]
        price = f" at {money(other['nightly_price'])} per night" if other.get("nightly_price") is not None else ""
        facts.append(fact("debate", f"The runner-up was “{title_of(items, runner_up)}”{price}.",
                          f"pool:{pool_id}/{runner_up}"))
    if final.get("confidence") is not None:
        facts.append(fact("debate", f"The overall confidence is {final['confidence']} on a scale from 0 to 1.",
                          f"final:{final.get('task_id')}/confidence"))
    risk = opinions.get("risk")
    if risk is not None:
        message, opinion = risk
        rows = [r for r in opinion.get("ranking", []) if isinstance(r, dict)]
        row = next((r for r in rows if r.get("property_id") == winner_id), None)
        for signal in (row or {}).get("signals", []):
            if isinstance(signal, dict) and signal.get("status") in STATUS_WORDS and isinstance(signal.get("evidence"), str):
                if signal["status"] == "CLEAR":
                    continue  # reassurance is not a remaining risk; it stays out of the risk section
                evidence = replace_ids(signal["evidence"].strip(), items)
                label = STATUS_WORDS[signal["status"]]
                if plain(signal.get("name")).lower() not in evidence.lower():  # do not say the same thing twice
                    label += f" on {plain(signal.get('name'))}"
                facts.append(fact("risks", f"{label}: {evidence}", f"message:{message.get('idempotency_key') or 'risk'}"))
    for agent in final.get("missing_agents", []):
        if isinstance(agent, str):
            facts.append(fact("risks", f"The {agent} agent did not report in time, so its view is missing.",
                              f"final:{final.get('task_id')}/missing_agents"))
    for limitation in final.get("limitations", []):
        if isinstance(limitation, str) and limitation.strip():
            facts.append(fact("risks", limitation, f"final:{final.get('task_id')}/limitations"))
    if not any(f["section"] == "risks" for f in facts):
        facts.append(fact("risks", "The risk check flagged no remaining concerns for this stay.",
                          f"final:{final.get('task_id')}/risks"))
    return facts


def template_text(facts: list[dict[str, str]]) -> str:
    def block(section: str, lead: str) -> str:
        sentences = [f["fact"] if f["fact"].endswith((".", "!", "?")) else f["fact"] + "." for f in facts
                     if f["section"] == section]
        return (lead + " " if lead else "") + " ".join(sentences) if sentences else ""
    return "\n\n".join(part for part in (block("why", ""), block("debate", "The debate:"),
                                         block("risks", "Remaining risks:")) if part)


class OllamaExplanationWriter:
    def __init__(self, base_url: str, model: str, *, timeout: float = 20.0, client: httpx.Client | None = None):
        self.client = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        self.model = model

    def write(self, facts: list[dict[str, str]]) -> str:
        listing = "\n".join(f"- {f['fact']}" for f in facts)
        prompt = (
            "Write a short, friendly explanation for a traveller (about 100 words, 5 to 7 sentences) of why this "
            "stay was recommended and which risks remain. Join related facts into flowing sentences, but add "
            "nothing: no opinions, advice, comparisons or interpretation; never say whether a number or score is "
            "high, low, good or bad; say nothing about the neighbourhood or the stay beyond the facts; copy every "
            "number and property name exactly from the facts and keep property names in curly quotes; end with "
            f"the remaining risks.\n\nFacts:\n{listing}"
        )
        try:
            response = self.client.post("/api/generate", json={"model": self.model, "prompt": prompt, "stream": False,
                                                                 "options": {"temperature": 0}})
            response.raise_for_status()
            text = response.json()["response"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ExplanationWriterUnavailable(type(exc).__name__) from exc
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
        if not text:
            raise ExplanationWriterUnavailable("empty response")
        return text


class ExplainerAgent:
    name = "explainer"
    input_events = frozenset({"ai.results.final"})

    def __init__(self, pools: PoolReader, history: DebateHistoryReader, writer: ExplanationWriter | None = None):
        self.pools, self.history, self.writer = pools, history, writer

    def handle(self, envelope: dict[str, Any], ctx: Context) -> list[Output]:
        final = envelope["payload"]
        pool_id = pool_id_for_task(ctx.task)
        if not pool_id:
            raise PermanentError("the task has no candidate pool, so there is nothing to explain from")
        ctx.guard.check("read_pool")
        pool = self.pools.get(pool_id)
        if pool is None:
            raise TransientError("the candidate pool is not readable yet")
        ctx.guard.check("read_debate_messages")
        messages = self.history.task_messages(final["task_id"], envelope["trace_id"],
                                              ["debate.round.0.opinion"])
        facts = build_facts(final, pool, messages)
        text, generated_by = template_text(facts), {"method": "template"}
        if self.writer is not None:
            try:
                draft = self.writer.write(facts)
            except ExplanationWriterUnavailable:
                draft = None
            if draft is not None and not check_grounded(draft, facts):
                text, generated_by = draft, {"method": "llm", "model": self.writer.model}
        problems = check_grounded(text, facts)
        if problems:  # the template is built from the facts, so this means a bug here, not bad data
            raise PermanentError("explanation is not grounded: " + "; ".join(problems[:3]))
        return [Output("ai.results.explained", {
            "task_id": final["task_id"],
            "explanation_text": text,
            "evidence_facts": [{"fact": f["fact"], "source_ref": f["source_ref"]} for f in facts],
            "generated_by": generated_by,
        })]
