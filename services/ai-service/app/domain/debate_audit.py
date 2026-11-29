from __future__ import annotations

from math import isfinite
from typing import Any

from ..agents.chair_decision import final_decision, make_decision

CHAIR_PRODUCER = "agent-chair"
AGENT_EVENTS = {"debate.round.0.opinion", "debate.round.2.response", "debate.round.2.vote"}
CHAIR_EVENTS = {"debate.round.1.challenge", "ai.results.final"}
DECIDED_FIELDS = (
    "recommended_property_id",
    "runner_up_property_id",
    "confidence",
    "outcome",
    "rationale",
    "risks",
    "dissent",
    "vote_tally",
    "missing_agents",
    "limitations",
    "decision_rule_applied",
)


class ReplayError(Exception):
    pass


def _violation(code: str, detail: str, message_id: Any = None) -> dict[str, Any]:
    return {"code": code, "message_id": message_id, "detail": detail}


def _pool_ids(pool: dict[str, Any]) -> set[str]:
    properties = pool.get("properties")
    if not isinstance(properties, list):
        return set()
    return {
        item["property_id"]
        for item in properties
        if isinstance(item, dict) and isinstance(item.get("property_id"), str)
    }


def _referenced_properties(event_type: str, payload: dict[str, Any]) -> list[tuple[str, Any]]:
    refs: list[tuple[str, Any]] = []
    if event_type == "debate.round.0.opinion":
        refs.append(("top1", payload.get("top1")))
        for row in payload.get("ranking") or []:
            refs.append(("ranking", row.get("property_id") if isinstance(row, dict) else row))
    elif event_type == "debate.round.1.challenge":
        refs.append(("subject_property_id", payload.get("subject_property_id")))
        if payload.get("rival_property_id") is not None:
            refs.append(("rival_property_id", payload.get("rival_property_id")))
        for row in payload.get("consolidated_ranking") or []:
            refs.append(("consolidated_ranking", row.get("property_id") if isinstance(row, dict) else row))
    elif event_type == "debate.round.2.vote":
        if payload.get("chosen_property_id") is not None:
            refs.append(("chosen_property_id", payload.get("chosen_property_id")))
    elif event_type == "ai.results.final":
        for field in ("recommended_property_id", "runner_up_property_id"):
            if payload.get(field) is not None:
                refs.append((field, payload.get(field)))
        for row in payload.get("dissent") or []:
            if isinstance(row, dict) and row.get("chosen_property_id") is not None:
                refs.append(("dissent", row.get("chosen_property_id")))
        tally = payload.get("vote_tally")
        if isinstance(tally, dict) and isinstance(tally.get("by_property"), dict):
            refs.extend(("vote_tally", property_id) for property_id in tally["by_property"])
        inputs = payload.get("decision_inputs")
        if isinstance(inputs, dict):
            refs.extend(("available_property_ids", item) for item in inputs.get("available_property_ids") or [])
    elif event_type == "ai.results.approval":
        refs.append(("recommended_property_id", payload.get("recommended_property_id")))
    return refs


def audit_debate(
    task: dict[str, Any],
    pool: dict[str, Any] | None,
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    task_id, trace_id = task.get("task_id"), task.get("trace_id")
    bad: list[dict[str, Any]] = []
    if pool is None:
        bad.append(_violation("POOL_MISSING", "the task has no stored property pool"))
        pool_ids: set[str] = set()
        pool_id = None
    else:
        pool_id = pool.get("pool_id")
        pool_ids = _pool_ids(pool)
        if pool.get("task_id") != task_id or pool.get("trace_id") != trace_id:
            bad.append(_violation("POOL_FOREIGN", f"pool {pool_id!r} belongs to another task or trace"))
        if task.get("pool_id") is not None and task.get("pool_id") != pool_id:
            bad.append(_violation("POOL_MISMATCH", "the task record names a different pool"))
    keys = {row.get("idempotency_key") for row in rows}
    finals = []
    parsed = []
    votes_by_agent: dict[str, int] = {}
    for row in rows:
        key, event_type = row.get("idempotency_key"), row.get("event_type")
        payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
        if row.get("trace_id") != trace_id:
            bad.append(_violation("TRACE_FOREIGN", f"message carries trace {row.get('trace_id')!r}", key))
        if row.get("task_id") != task_id or payload.get("task_id") != task_id:
            bad.append(_violation("TASK_FOREIGN", "message belongs to another task", key))
        own_key = f"{event_type}-{task_id}"
        if not isinstance(key, str) or key != own_key and not key.startswith(own_key + "-"):
            bad.append(_violation("KEY_FOREIGN", "idempotency key does not name this task", key))
        agent = payload.get("agent")
        if event_type in AGENT_EVENTS and row.get("producer") != f"agent-{agent}":
            bad.append(_violation("PRODUCER_MISMATCH", f"{event_type} from {row.get('producer')!r} says {agent!r}", key))
        if event_type in CHAIR_EVENTS and row.get("producer") != CHAIR_PRODUCER:
            bad.append(_violation("PRODUCER_MISMATCH", f"{event_type} was not produced by the chair", key))
        if event_type == "ai.requests.parsed":
            parsed.append(row)
            if pool_id is not None and payload.get("pool_id") != pool_id:
                bad.append(_violation("POOL_MISMATCH", "parsed request names another pool", key))
        if event_type == "debate.round.0.opinion" and pool_id is not None and payload.get("pool_id") != pool_id:
            bad.append(_violation("POOL_MISMATCH", "opinion was made for another pool", key))
        if event_type == "debate.round.2.vote" and isinstance(agent, str):
            votes_by_agent[agent] = votes_by_agent.get(agent, 0) + 1
        if event_type == "ai.results.final":
            finals.append(row)
        for label, property_id in _referenced_properties(event_type, payload):
            if property_id not in pool_ids:
                bad.append(_violation("PROPERTY_FOREIGN", f"{label} {property_id!r} is not in this task's pool", key))
        for ref in payload.get("evidence_refs") or []:
            if ref not in keys:
                bad.append(_violation("EVIDENCE_FOREIGN", f"evidence reference {ref!r} is not a message of this task", key))
    for agent, count in sorted(votes_by_agent.items()):
        if count > 1:
            bad.append(_violation("DUPLICATE_VOTE", f"{agent} has {count} stored votes"))
    if len(parsed) > 1:
        bad.append(_violation("DUPLICATE_PARSED", f"{len(parsed)} parsed requests are stored"))
    if len(finals) > 1:
        bad.append(_violation("DUPLICATE_FINAL", f"{len(finals)} final results are stored"))
    for final in finals:
        bad.extend(_audit_decision_inputs(final, rows, pool_id))
    return bad


def _audit_decision_inputs(
    final: dict[str, Any],
    rows: list[dict[str, Any]],
    pool_id: Any,
) -> list[dict[str, Any]]:
    key = final.get("idempotency_key")
    inputs = (final.get("payload") or {}).get("decision_inputs")
    if inputs is None:
        return [_violation("NOT_REPLAYABLE", "final result has no decision_inputs", key)]
    if not isinstance(inputs, dict):
        return [_violation("DECISION_INPUTS", "decision_inputs must be an object", key)]
    bad = []
    if pool_id is not None and inputs.get("pool_id") != pool_id:
        bad.append(_violation("POOL_MISMATCH", "decision_inputs names another pool", key))
    by_key = {row.get("idempotency_key"): row for row in rows}
    try:
        references = _input_references(inputs)
    except ReplayError as exc:
        return [*bad, _violation("DECISION_INPUTS", str(exc), key)]
    for agent, message_id, event_type in references:
        row = by_key.get(message_id)
        if row is None:
            bad.append(_violation("INPUT_MISSING", f"decision input {message_id!r} is not a message of this task", key))
            continue
        payload = row.get("payload") or {}
        if row.get("event_type") != event_type or agent is not None and payload.get("agent") != agent:
            bad.append(_violation("INPUT_MISMATCH", f"decision input {message_id!r} is not the {event_type} it claims", key))
    return bad


def _input_references(inputs: dict[str, Any]) -> list[tuple[str | None, Any, str]]:
    refs: list[tuple[str | None, Any, str]] = []
    opinions = inputs.get("opinion_message_ids")
    votes = inputs.get("vote_message_ids")
    if not isinstance(opinions, dict) or not isinstance(votes, dict):
        raise ReplayError("decision_inputs must map agents to opinion and vote message ids")
    refs.extend((agent, message_id, "debate.round.0.opinion") for agent, message_id in sorted(opinions.items()))
    refs.extend((agent, message_id, "debate.round.2.vote") for agent, message_id in sorted(votes.items()))
    for field, event_type in (
        ("challenge_message_ids", "debate.round.1.challenge"),
        ("response_message_ids", "debate.round.2.response"),
    ):
        values = inputs.get(field)
        if not isinstance(values, list):
            raise ReplayError(f"decision_inputs.{field} must be a list")
        refs.extend((None, message_id, event_type) for message_id in values)
    return refs


def _candidates(pool: dict[str, Any]) -> dict[str, float]:
    candidates = {}
    for item in pool.get("properties") or []:
        if not isinstance(item, dict):
            raise ReplayError("pool contains a non-object candidate")
        property_id, price = item.get("property_id"), item.get("nightly_price")
        if (
            not isinstance(property_id, str)
            or not property_id
            or not isinstance(price, int | float)
            or isinstance(price, bool)
            or not isfinite(float(price))
            or price <= 0
        ):
            raise ReplayError("pool contains an invalid candidate price or id")
        candidates[property_id] = float(price)
    return candidates


def replay_decision(pool: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    finals = [row for row in rows if row.get("event_type") == "ai.results.final"]
    if len(finals) != 1:
        raise ReplayError(f"expected one stored final result, found {len(finals)}")
    stored = finals[0]["payload"]
    if not pool.get("properties"):
        return make_decision({}, {}, {}, set(), [])
    inputs = stored.get("decision_inputs")
    if not isinstance(inputs, dict):
        raise ReplayError("final result has no decision_inputs")
    by_key = {row.get("idempotency_key"): row for row in rows}

    def payload_of(message_id: Any, event_type: str, agent: str | None = None) -> dict[str, Any]:
        row = by_key.get(message_id)
        if row is None or row.get("event_type") != event_type:
            raise ReplayError(f"stored {event_type} {message_id!r} was not found")
        payload = row.get("payload")
        if not isinstance(payload, dict) or agent is not None and payload.get("agent") != agent:
            raise ReplayError(f"stored {event_type} {message_id!r} does not match its agent")
        return payload

    _input_references(inputs)
    opinions = {
        agent: payload_of(message_id, "debate.round.0.opinion", agent)
        for agent, message_id in inputs["opinion_message_ids"].items()
    }
    votes = {
        agent: payload_of(message_id, "debate.round.2.vote", agent)
        for agent, message_id in inputs["vote_message_ids"].items()
    }
    challenged = {
        payload_of(message_id, "debate.round.1.challenge").get("to_agent")
        for message_id in inputs["challenge_message_ids"]
    }
    responding = {
        payload_of(message_id, "debate.round.2.response").get("agent")
        for message_id in inputs["response_message_ids"]
    }
    available = inputs.get("available_property_ids")
    checked = inputs.get("availability_checked")
    if not isinstance(available, list) or not isinstance(checked, bool):
        raise ReplayError("decision_inputs has an invalid availability record")
    return final_decision(
        opinions, votes, _candidates(pool), set(available), challenged, responding, checked
    )


def compare_replay(stored: dict[str, Any], replayed: dict[str, Any]) -> dict[str, Any]:
    return {
        field: {"stored": stored.get(field), "replayed": replayed.get(field)}
        for field in DECIDED_FIELDS
        if stored.get(field) != replayed.get(field)
    }


def check_task(
    task: dict[str, Any],
    pool: dict[str, Any] | None,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    violations = audit_debate(task, pool, rows)
    final_rows = [row for row in rows if row.get("event_type") == "ai.results.final"]
    report: dict[str, Any] = {
        "task_id": task.get("task_id"),
        "trace_id": task.get("trace_id"),
        "state": task.get("state"),
        "messages": len(rows),
        "violations": violations,
        "isolated": not violations,
        "replay": None,
    }
    if pool is not None and len(final_rows) == 1:
        try:
            replayed = replay_decision(pool, rows)
        except (ReplayError, KeyError, TypeError, ValueError) as exc:
            report["replay"] = {"matches": False, "error": str(exc), "differences": {}}
        else:
            differences = compare_replay(final_rows[0]["payload"], replayed)
            report["replay"] = {"matches": not differences, "error": None, "differences": differences}
    return report
