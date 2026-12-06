from __future__ import annotations

import re
import threading
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from math import isfinite
from typing import Any

from event_contracts import make_envelope
from platform_kit import PermanentError, TransientError

from ..clients.availability import AvailabilityVerifier
from ..harness import plan as plan_logic
from ..harness.guard import ActionGuard
from ..harness.plan_store import PlanConflict, PlanStore
from ..harness.runner import CLOSED, Context, Output, output_idempotency_key
from ..harness.validation import InvalidOutput, check_output
from .chair_decision import (
    build_challenges,
    compute_disagreement,
    consolidated_ranking,
    final_decision,
    make_decision,
)
from .chair_store import ANALYSIS_AGENTS, VOTING_AGENTS, ChairStore
from .evidence import DebateEvidenceReader
from .pool_access import PoolReader

ROUND_ZERO_SECONDS = 15
ROUND_TWO_SECONDS = 10
QUORUM = 2


class ChairAgent:
    name = "chair"
    input_events = frozenset({
        "ai.requests.parsed",
        "debate.round.0.opinion",
        "debate.round.2.response",
        "debate.round.2.vote",
    })

    def __init__(
        self,
        store: ChairStore,
        plans: PlanStore,
        pools: PoolReader,
        availability: AvailabilityVerifier,
        evidence: DebateEvidenceReader,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self.store, self.plans, self.pools = store, plans, pools
        self.availability, self.evidence, self.clock = availability, evidence, clock
        self._locks: dict[str, threading.RLock] = {}
        self._locks_guard = threading.Lock()

    def handle(self, envelope: dict[str, Any], ctx: Context) -> list[Output]:
        payload = envelope["payload"]
        task_id, trace_id = payload.get("task_id"), envelope["trace_id"]
        if task_id != ctx.task.get("task_id") or trace_id != ctx.task.get("trace_id"):
            raise PermanentError("chair input does not match the task context")
        with self._lock(task_id):
            pool = self._load_pool(
                task_id, trace_id, ctx.task, payload, envelope["event_type"]
            )
            pool_id = pool["pool_id"]
            ctx.task["pool_id"] = pool_id
            pool_ids = self._pool_ids(pool)
            now = self.clock()
            started_at = self._pool_created_at(pool)
            plan = self._ensure_plan(task_id, trace_id, pool, started_at)
            self.store.initialize(
                task_id, trace_id, pool_id, started_at,
                started_at + timedelta(seconds=ROUND_ZERO_SECONDS),
            )
            event_at = self._event_time(envelope)
            if envelope["event_type"] == "ai.requests.parsed":
                if not pool["properties"]:
                    self._queue_no_match(task_id, plan, now)
            elif envelope["event_type"] == "debate.round.0.opinion":
                self._validate_agent_message(envelope, ctx.task, pool_ids)
                self.store.record_opinion(
                    task_id, payload.get("agent"), payload, envelope["idempotency_key"], event_at, now,
                )
            else:
                self._validate_agent_message(envelope, ctx.task, pool_ids)
                self.store.record_round2(task_id, envelope["event_type"], payload, event_at, now)
            return self._advance(task_id, self.clock())

    def outputs_published(self, task: dict[str, Any], outputs: list[Output]) -> None:
        keys = [
            output_idempotency_key(task["task_id"], self.name, output)
            for output in outputs
        ]
        self.store.acknowledge(task["task_id"], keys)

    def sweep(self, now: datetime | None = None) -> list[tuple[dict[str, Any], list[Output]]]:
        at = now or self.clock()
        batches: dict[str, tuple[dict[str, Any], list[Output]]] = {}
        for task in self.store.pending():
            if task.get("state") in CLOSED:
                self.store.discard_pending(task["task_id"])
                continue
            outputs = self._pending_outputs(task)
            if outputs:
                batches[task["task_id"]] = (task, outputs)
        for task in self.store.due(at):
            task_id = task["task_id"]
            if task_id in batches:
                continue
            if task.get("state") in CLOSED:
                self.store.discard_pending(task_id)
                continue
            with self._lock(task_id):
                outputs = self._advance(task_id, at)
                updated = self.store.get(task_id)
                if updated is not None and outputs:
                    batches[task_id] = (updated, outputs)
        return list(batches.values())

    def _load_pool(
        self,
        task_id: str,
        trace_id: str,
        task: dict[str, Any],
        payload: dict[str, Any],
        event_type: str,
    ) -> dict[str, Any]:
        pool_id = payload.get("pool_id") or task.get("pool_id") or f"pool-{task_id}"
        if not isinstance(pool_id, str) or not pool_id:
            raise PermanentError("chair input has no pool_id")
        ActionGuard(self.name).check("read_pool")
        pool = self.pools.get(pool_id)
        if pool is None:
            raise TransientError("parsed property pool is not persisted yet")
        if pool.get("pool_id") != pool_id or pool.get("task_id") != task_id or pool.get("trace_id") != trace_id:
            raise PermanentError("property pool does not belong to this task and trace")
        if not isinstance(pool.get("properties"), list) or not isinstance(pool.get("requirements"), dict):
            raise PermanentError("property pool has an invalid shape")
        if event_type == "ai.requests.parsed" and (
            payload.get("pool_size") != len(pool["properties"])
            or payload.get("requirements") != pool["requirements"]
        ):
            raise PermanentError("parsed request does not match the stored property pool")
        return pool

    @staticmethod
    def _pool_ids(pool: dict[str, Any]) -> set[str]:
        property_ids = []
        for item in pool["properties"]:
            if not isinstance(item, dict):
                raise PermanentError("property pool contains a non-object candidate")
            property_id = item.get("property_id")
            if not isinstance(property_id, str) or not property_id:
                raise PermanentError("property pool contains an invalid property_id")
            property_ids.append(property_id)
        if len(set(property_ids)) != len(property_ids):
            raise PermanentError("property pool contains duplicate property ids")
        return set(property_ids)

    @staticmethod
    def _audit_context(pool: dict[str, Any]) -> dict[str, Any]:
        pool_id = pool.get("pool_id")
        requirements = pool.get("requirements")
        properties = pool.get("properties")
        if (
            not isinstance(pool_id, str)
            or not pool_id
            or not isinstance(requirements, dict)
            or not isinstance(properties, list)
        ):
            raise PermanentError("property pool cannot provide fairness audit context")
        facts = []
        for item in properties:
            if not isinstance(item, dict):
                raise PermanentError("property pool contains an invalid fairness candidate")
            property_id = item.get("property_id")
            city, property_type = item.get("city"), item.get("property_type")
            price, capacity = item.get("nightly_price"), item.get("capacity")
            rating, review_count = item.get("rating"), item.get("review_count")
            amenities = item.get("amenities")
            if (
                not isinstance(property_id, str)
                or not property_id
                or not isinstance(city, str)
                or not city.strip()
                or not isinstance(property_type, str)
                or not property_type.strip()
                or not isinstance(price, int | float)
                or isinstance(price, bool)
                or not isfinite(float(price))
                or price <= 0
                or not isinstance(capacity, int)
                or isinstance(capacity, bool)
                or capacity < 1
                or not isinstance(rating, int | float)
                or isinstance(rating, bool)
                or not isfinite(float(rating))
                or not 0 <= rating <= 5
                or not isinstance(review_count, int)
                or isinstance(review_count, bool)
                or review_count < 0
                or not isinstance(amenities, list)
                or any(not isinstance(amenity, str) or not amenity for amenity in amenities)
            ):
                raise PermanentError(f"property {property_id!r} has invalid fairness facts")
            facts.append({
                "property_id": property_id,
                "city": city,
                "property_type": property_type,
                "nightly_price": float(price),
                "capacity": capacity,
                "rating": float(rating),
                "review_count": review_count,
                "amenities": sorted(set(amenities)),
            })
        return {
            "pool_id": pool_id,
            "requirements": requirements,
            "properties": facts,
        }

    @staticmethod
    def _validate_agent_message(envelope: dict[str, Any], task: dict[str, Any], pool_ids: set[str]) -> None:
        agent = envelope["payload"].get("agent")
        if agent not in VOTING_AGENTS:
            raise PermanentError(f"unknown debate agent {agent!r}")
        if envelope.get("actor_id") != f"agent-{agent}":
            raise PermanentError("debate agent actor_id does not match the payload agent")
        try:
            check_output(envelope, task=task, pool_ids=pool_ids, agent=agent)
        except InvalidOutput as exc:
            raise PermanentError(f"invalid debate message: {', '.join(exc.codes)}") from exc

    @staticmethod
    def _pool_created_at(pool: dict[str, Any]) -> datetime:
        value = pool.get("created_at")
        if not isinstance(value, str):
            raise PermanentError("property pool has no created_at timestamp")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise PermanentError("property pool has an invalid created_at timestamp") from exc
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)

    @staticmethod
    def _event_time(envelope: dict[str, Any]) -> datetime:
        value = envelope.get("timestamp")
        if not isinstance(value, str):
            raise PermanentError("chair input has an invalid timestamp")
        try:
            event_at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise PermanentError("chair input has an invalid timestamp") from exc
        if event_at.tzinfo is None:
            raise PermanentError("chair input timestamp must include a timezone")
        return event_at.astimezone(UTC)

    def _ensure_plan(self, task_id: str, trace_id: str, pool: dict[str, Any], at: datetime) -> dict[str, Any]:
        existing = self.plans.get_by_trace(trace_id)
        if existing is not None:
            if existing.get("task_id") != task_id:
                raise PermanentError("plan belongs to a different task")
            return existing
        plan = plan_logic.new_plan(task_id, trace_id)
        for step_id in (1, 2):
            plan_logic.start(plan, step_id, at)
            plan_logic.complete(plan, step_id, at)
        if pool["properties"]:
            plan_logic.start(plan, 3, at)
        else:
            for step_id in range(3, 8):
                plan_logic.skip(plan, step_id, "no candidate properties", at)
        try:
            self.plans.save(plan)
            return plan
        except PlanConflict as exc:
            existing = self.plans.get_by_trace(trace_id)
            if existing is None or existing.get("task_id") != task_id:
                raise TransientError("another chair is creating the task plan") from exc
            return existing

    def _advance(self, task_id: str, now: datetime) -> list[Output]:
        task = self.store.get(task_id)
        if task is None:
            return []
        pending = self._pending_outputs(task)
        if pending:
            return pending
        chair = task.get("chair") or {}
        phase = chair.get("phase")
        if phase == "COLLECTING_OPINIONS":
            opinions = self._opinions(chair)
            deadline = (task.get("deadlines") or {}).get("round0")
            all_opinions = ANALYSIS_AGENTS.issubset(opinions)
            timed_out = isinstance(deadline, datetime) and now >= deadline
            if all_opinions or timed_out:
                if len(opinions) < QUORUM:
                    self._stop_without_quorum(task, opinions, now)
                    return []
                return self._queue_challenges(task, opinions, now)
        if phase == "COLLECTING_VOTES":
            challenges = chair.get("challenges", [])
            expected_agents = {item["to_agent"] for item in challenges if item.get("to_agent") in VOTING_AGENTS}
            votes = chair.get("votes", {})
            responses = chair.get("responses", {})
            received_agents = {row.get("agent") for row in responses.values()}
            complete = expected_agents.issubset(votes) and expected_agents.issubset(received_agents)
            deadline = (task.get("deadlines") or {}).get("round2")
            timed_out = isinstance(deadline, datetime) and now >= deadline
            if complete or timed_out:
                return self._queue_final(task, now)
        return []

    def _queue_challenges(
        self, task: dict[str, Any], opinions: dict[str, dict[str, Any]], now: datetime
    ) -> list[Output]:
        chair = task["chair"]
        refs = {agent: row["message_id"] for agent, row in chair["opinions"].items()}
        ActionGuard(self.name).check("read_debate_messages")
        self.evidence.get_messages(task["task_id"], task["trace_id"], list(refs.values()))
        pool = self.pools.get(chair["pool_id"])
        if pool is None:
            raise TransientError("property pool is not persisted")
        audit_context = self._audit_context(pool)
        challenge_payloads = build_challenges(task["task_id"], opinions, refs, now, audit_context)
        if not isinstance(challenge_payloads, list) or any(
            not isinstance(payload, dict) for payload in challenge_payloads
        ):
            raise PermanentError("challenge builder must return a list of challenge objects")
        expected_targets = set(opinions) | {"auditor"}
        targets = [payload.get("to_agent") for payload in challenge_payloads]
        challenge_ids = [payload.get("challenge_id") for payload in challenge_payloads]
        if (
            any(not isinstance(target, str) or not target for target in targets)
            or set(targets) != expected_targets
            or len(targets) != len(expected_targets)
            or any(
                not isinstance(challenge_id, str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", challenge_id)
                for challenge_id in challenge_ids
            )
            or len(set(challenge_ids)) != len(challenge_ids)
        ):
            raise PermanentError("challenge builder did not produce one unique challenge per expected agent")
        for payload in challenge_payloads:
            if payload.get("rival_property_id") is None:
                payload.pop("rival_property_id", None)
            evidence_refs = payload.get("evidence_refs")
            if (
                payload.get("kind") != ("AUDIT" if payload.get("to_agent") == "auditor" else "DISAGREEMENT")
                or payload.get("round") != 1
                or not isinstance(evidence_refs, list)
                or any(not isinstance(ref, str) or not ref for ref in evidence_refs)
                or set(evidence_refs) != set(refs.values())
                or not isinstance(payload.get("question"), str)
                or not payload["question"].strip()
                or payload.get("to_agent") == "auditor"
                and not isinstance(payload.get("audit_context"), dict)
            ):
                raise PermanentError("challenge builder returned an invalid challenge payload")
        outputs = [Output("debate.round.1.challenge", payload) for payload in challenge_payloads]
        for output in outputs:
            self._validate_output(task, output, self._pool_ids(pool))
        missing = sorted(ANALYSIS_AGENTS.difference(opinions))
        disagreement = compute_disagreement(opinions)
        ranking = consolidated_ranking(opinions)
        self._advance_plan_after_opinions(task["trace_id"], len(opinions), now)
        fields = {
            "chair.challenges": challenge_payloads,
            "chair.disagreement": disagreement,
            "chair.consolidated_ranking": ranking,
            "chair.missing_round_zero": missing,
            "deadlines.round2": now + timedelta(seconds=ROUND_TWO_SECONDS),
        }
        self._queue(task["task_id"], "COLLECTING_OPINIONS", "COLLECTING_VOTES", outputs, now, fields)
        updated = self.store.get(task["task_id"])
        return self._pending_outputs(updated or {})

    def _queue_final(self, task: dict[str, Any], now: datetime) -> list[Output]:
        chair = task["chair"]
        opinions = self._opinions(chair)
        votes = chair.get("votes", {})
        self._require_final_evidence(task, chair)
        pool_id = chair.get("pool_id")
        pool = self.pools.get(pool_id) if isinstance(pool_id, str) else None
        if pool is None:
            raise TransientError("property pool is not persisted")
        ranked = consolidated_ranking(opinions)
        requirements = pool["requirements"]
        dates = self._stay_dates(requirements)
        available: set[str] = set()
        availability_verified = dates is not None
        if dates is not None:
            guard = ActionGuard(self.name)
            guard.check("read_availability")
            for row in ranked:
                property_id = row["property_id"]
                if self.availability.is_available(property_id, dates[0], dates[1]):
                    available.add(property_id)
        candidates = {}
        for item in pool["properties"]:
            if not isinstance(item, dict):
                raise PermanentError("property pool contains a non-object candidate")
            property_id, price = item.get("property_id"), item.get("nightly_price")
            if (
                not isinstance(property_id, str)
                or not property_id
                or not isinstance(price, int | float)
                or isinstance(price, bool)
                or not isfinite(float(price))
                or price <= 0
            ):
                raise PermanentError("property pool contains an invalid candidate price or id")
            candidates[property_id] = float(price)
        if dates is None:
            # The guest gave no stay dates (the brief's own example has none), so there is nothing to re-check. Every
            # candidate stays in the running; the result records availability_checked=false and says so in limitations.
            available = set(candidates)
        challenges = chair.get("challenges", [])
        responses = chair.get("responses", {})
        expected_agents = {item["to_agent"] for item in challenges}
        response_agents = {row.get("agent") for row in responses.values()}
        final = final_decision(
            opinions, votes, candidates, available, expected_agents, response_agents, availability_verified
        )
        missing_agents = final["missing_agents"]
        final["decision_inputs"] = {
            "pool_id": pool["pool_id"],
            "opinion_message_ids": {
                agent: chair["opinions"][agent]["message_id"] for agent in sorted(opinions)
            },
            "challenge_message_ids": sorted(
                output_idempotency_key(task["task_id"], self.name, Output("debate.round.1.challenge", item))
                for item in challenges
            ),
            "response_message_ids": sorted(
                output_idempotency_key(task["task_id"], row["agent"], Output("debate.round.2.response", row))
                for row in responses.values()
            ),
            "vote_message_ids": {
                agent: output_idempotency_key(task["task_id"], agent, Output("debate.round.2.vote", row))
                for agent, row in sorted(votes.items())
            },
            "available_property_ids": sorted(available),
            "availability_checked": availability_verified,
        }
        plan = self.plans.get_by_trace(task["trace_id"])
        if plan is None or plan.get("task_id") != task["task_id"]:
            raise TransientError("chair plan is not persisted")
        final["plan_id"] = plan["plan_id"]
        final["availability_verified_at"] = plan_logic.iso(self.clock())
        final["status"] = "AWAITING_APPROVAL"
        output = Output("ai.results.final", final)
        self._validate_output(task, output, self._pool_ids(pool))
        self._finish_plan(task["trace_id"], missing_agents, availability_verified, now)
        fields = {"chair.final_payload": final}
        self._queue(task["task_id"], "COLLECTING_VOTES", "DECIDED", [output], now, fields)
        updated = self.store.get(task["task_id"])
        return self._pending_outputs(updated or {})

    def _require_final_evidence(self, task: dict[str, Any], chair: dict[str, Any]) -> None:
        refs = [row["message_id"] for row in chair.get("opinions", {}).values()]
        refs.extend(
            output_idempotency_key(
                task["task_id"], self.name, Output("debate.round.1.challenge", challenge)
            )
            for challenge in chair.get("challenges", [])
        )
        refs.extend(
            output_idempotency_key(
                task["task_id"], row["agent"], Output("debate.round.2.response", row)
            )
            for row in chair.get("responses", {}).values()
        )
        refs.extend(
            output_idempotency_key(
                task["task_id"], row["agent"], Output("debate.round.2.vote", row)
            )
            for row in chair.get("votes", {}).values()
        )
        refs.extend(
            message_id
            for row in (*chair.get("responses", {}).values(), *chair.get("votes", {}).values())
            for message_id in row.get("evidence_refs", [])
        )
        unique_refs = list(dict.fromkeys(refs))
        ActionGuard(self.name).check("read_debate_messages")
        self.evidence.get_messages(task["task_id"], task["trace_id"], unique_refs)

    def _queue_no_match(self, task_id: str, plan: dict[str, Any], now: datetime) -> None:
        final = make_decision({}, {}, {}, set(), [])
        task = self.store.get(task_id)
        if task is None:
            raise TransientError("chair task is not persisted")
        final["decision_inputs"] = {
            "pool_id": (task.get("chair") or {}).get("pool_id") or task.get("pool_id"),
            "opinion_message_ids": {},
            "challenge_message_ids": [],
            "response_message_ids": [],
            "vote_message_ids": {},
            "available_property_ids": [],
            "availability_checked": False,
        }
        final["plan_id"] = plan["plan_id"]
        final["availability_verified_at"] = plan_logic.iso(now)
        final["status"] = "AWAITING_APPROVAL"
        output = Output("ai.results.final", final)
        self._validate_output(task, output, set())
        self._queue(
            task_id,
            "COLLECTING_OPINIONS",
            "DECIDED",
            [output],
            now,
            {"chair.final_payload": final},
        )

    def _validate_output(self, task: dict[str, Any], output: Output, pool_ids: set[str]) -> None:
        task_id = task["task_id"]
        pool_id = task.get("pool_id") or (task.get("chair") or {}).get("pool_id")
        task_with_pool = {**task, "pool_id": pool_id}
        key = output_idempotency_key(task_id, self.name, output)
        envelope = make_envelope(
            output.event_type,
            "ai_task",
            task_id,
            {"task_id": task_id, **output.payload},
            actor_id=f"agent-{self.name}",
            idempotency_key=key,
            trace_id=task["trace_id"],
        )
        try:
            check_output(envelope, task=task_with_pool, pool_ids=pool_ids, agent=self.name)
        except InvalidOutput as exc:
            raise PermanentError(f"chair generated invalid output: {', '.join(exc.codes)}") from exc

    def _queue(
        self,
        task_id: str,
        phase: str,
        next_phase: str,
        outputs: list[Output],
        now: datetime,
        fields: dict[str, Any],
    ) -> None:
        records = [{
            "idempotency_key": output_idempotency_key(task_id, self.name, output),
            "event_type": output.event_type,
            "payload": output.payload,
        } for output in outputs]
        self.store.set_pending(task_id, phase, next_phase, records, now, fields)

    def _stop_without_quorum(self, task: dict[str, Any], opinions: dict[str, dict[str, Any]], now: datetime) -> None:
        missing = sorted(ANALYSIS_AGENTS.difference(opinions))

        def stop(plan: dict[str, Any]) -> bool:
            step = plan_logic.step(plan, 3)
            if step["status"] != plan_logic.RUNNING:
                return False
            step["retries_left"] = 0
            plan_logic.fail(plan, 3, "round-zero opinion quorum was not met before its deadline", now)
            return True

        self._update_plan(task["trace_id"], stop)
        self.store.mark_failed(
            task["task_id"],
            "round-zero opinion quorum was not met before its deadline",
            now,
            missing,
        )

    def _advance_plan_after_opinions(self, trace_id: str, count: int, now: datetime) -> None:
        def advance(plan: dict[str, Any]) -> bool:
            changed = False
            step3 = plan_logic.step(plan, 3)
            if step3["status"] == plan_logic.RUNNING:
                plan_logic.complete(plan, 3, now, partial=f"{count} of 3 agents" if count < 3 else None)
                changed = True
            if plan_logic.step(plan, 4)["status"] == plan_logic.PENDING:
                plan_logic.start(plan, 4, now)
                plan_logic.complete(plan, 4, now)
                changed = True
            if plan_logic.step(plan, 5)["status"] == plan_logic.PENDING:
                plan_logic.start(plan, 5, now)
                changed = True
            return changed

        self._update_plan(trace_id, advance)

    def _finish_plan(
        self, trace_id: str, missing_agents: list[str], availability_verified: bool, now: datetime
    ) -> None:
        def finish(plan: dict[str, Any]) -> bool:
            changed = False
            step5 = plan_logic.step(plan, 5)
            if step5["status"] == plan_logic.RUNNING:
                partial = f"missing responses or votes from {', '.join(missing_agents)}" if missing_agents else None
                plan_logic.complete(plan, 5, now, partial=partial)
                changed = True
            step6 = plan_logic.step(plan, 6)
            if step6["status"] == plan_logic.PENDING:
                plan_logic.start(plan, 6, now)
                if availability_verified:
                    plan_logic.complete(plan, 6, now)
                else:
                    plan_logic.skip(plan, 6, "stay dates could not be verified", now)
                changed = True
            step7 = plan_logic.step(plan, 7)
            if step7["status"] == plan_logic.PENDING:
                plan_logic.start(plan, 7, now)
                plan_logic.complete(plan, 7, now)
                changed = True
            return changed

        self._update_plan(trace_id, finish)

    def _update_plan(self, trace_id: str, mutation: Callable[[dict[str, Any]], bool]) -> None:
        for _ in range(5):
            plan = self.plans.get_by_trace(trace_id)
            if plan is None:
                raise TransientError("chair plan is not persisted")
            if not mutation(plan):
                return
            try:
                self.plans.save(plan)
                return
            except PlanConflict:
                continue
        raise TransientError("chair plan changed repeatedly while being updated")

    @staticmethod
    def _stay_dates(requirements: dict[str, Any]) -> tuple[date, date] | None:
        check_in, check_out = requirements.get("check_in"), requirements.get("check_out")
        if not isinstance(check_in, str) or not isinstance(check_out, str):
            return None
        try:
            start, end = date.fromisoformat(check_in), date.fromisoformat(check_out)
        except ValueError:
            return None
        return (start, end) if end > start else None

    @staticmethod
    def _opinions(chair: dict[str, Any]) -> dict[str, dict[str, Any]]:
        return {
            agent: row["payload"]
            for agent, row in chair.get("opinions", {}).items()
            if agent in ANALYSIS_AGENTS and isinstance(row, dict) and isinstance(row.get("payload"), dict)
        }

    def _pending_outputs(self, task: dict[str, Any]) -> list[Output]:
        pending = (task.get("chair") or {}).get("pending") or {}
        rows = pending.get("outputs", [])
        if not isinstance(rows, list):
            raise PermanentError("persisted chair pending outputs must be a list")
        outputs = []
        for row in rows:
            if (
                not isinstance(row, dict)
                or not isinstance(row.get("event_type"), str)
                or not isinstance(row.get("payload"), dict)
            ):
                raise PermanentError("persisted chair pending output has an invalid shape")
            output = Output(row["event_type"], row["payload"])
            key = output_idempotency_key(task["task_id"], self.name, output)
            if row.get("idempotency_key") != key:
                raise PermanentError("persisted chair output idempotency key does not match its payload")
            outputs.append(output)
        return outputs

    def _lock(self, task_id: str) -> threading.RLock:
        with self._locks_guard:
            return self._locks.setdefault(task_id, threading.RLock())
