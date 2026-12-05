from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("fastapi")

from app.domain.ai_stats import summarize_ai  # noqa: E402
from app.main import create_analytics_app  # noqa: E402
from fakes import FakeKafkaStats, MemoryStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from test_ingest import FakeKafka, bearer, make_app  # noqa: E402

T0 = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


def msg(task, event_type, seconds, agent=None, **payload):
    return {
        "task_id": task,
        "event_type": event_type,
        "timestamp": T0 + timedelta(seconds=seconds),
        "producer": f"agent-{agent}" if agent else "ai-service",
        "payload": {**({"agent": agent} if agent else {}), **payload},
    }


def debate(task, base=0):
    return [
        msg(task, "ai.requests.created", base),
        msg(task, "ai.requests.parsed", base + 1, "parser"),
        msg(task, "debate.round.0.opinion", base + 3, "matcher"),
        msg(task, "debate.round.0.opinion", base + 5, "risk"),
        msg(task, "debate.round.0.opinion", base + 4, "value"),
        msg(
            task,
            "debate.round.1.challenge",
            base + 6,
            kind="DISAGREEMENT",
            disagreement={"score": 0.5, "top1_by_agent": {"matcher": "p1", "risk": "p2", "value": "p1"}},
        ),
        msg(task, "debate.round.1.challenge", base + 6, kind="AUDIT", disagreement={}),
        msg(task, "debate.round.2.vote", base + 8, "matcher", vote="KEEP"),
        msg(task, "debate.round.2.vote", base + 9, "risk", vote="SWITCH"),
        msg(task, "debate.round.2.vote", base + 10, "value", vote="ABSTAIN"),
        msg(task, "ai.results.final", base + 12, dissent=[{"agent": "risk"}]),
    ]


def test_every_number_from_one_small_debate():
    out = summarize_ai(
        debate("t1"),
        [{"decision": "REJECTED", "fields": {"reason_category": "OTHER"}}],
        {"precision_at_10": 0.7, "recall_at_10": 0.6},
        7,
    )
    assert out["challenge_count"] == 2 and out["votes"] == {"KEEP": 1, "SWITCH": 1, "ABSTAIN": 1}
    assert out["dissent_rate"] == 1.0 and (out["precision_at_10"], out["recall_at_10"]) == (0.7, 0.6)
    assert out["disagreement_size"] == {"challenged_debates": 1, "avg_distinct_top1": 2.0, "avg_score": 0.5}
    timeline = {(t["agent"], t["event_type"]): t for t in out["agent_timeline"]}
    assert timeline[("matcher", "debate.round.0.opinion")] == {
        "agent": "matcher",
        "event_type": "debate.round.0.opinion",
        "n": 1,
        "median_seconds": 3.0,
        "max_seconds": 3.0,
    }
    assert ("system", "ai.results.final") in timeline and not any(k[1] == "ai.requests.created" for k in timeline)
    assert out["approval_categories"] == {
        "decisions": {"APPROVED_AS_IS": 0, "EDITED": 0, "REJECTED": 1},
        "rejection_reasons": {"OTHER": 1},
    }


def test_a_debate_with_several_disagreement_challenges_counts_once():
    rows = debate("t1") + debate("t2", 100)
    # the chair challenges a second agent in t1 over the same disagreement: two records, still one disputed debate
    rows.append(
        msg(
            "t1",
            "debate.round.1.challenge",
            6,
            kind="DISAGREEMENT",
            disagreement={"score": 0.5, "top1_by_agent": {"matcher": "p1", "risk": "p2", "value": "p1"}},
        )
    )
    out = summarize_ai(rows, [], None, 7)
    assert out["challenge_count"] == 5  # t1: 3 records (2 disagreement, 1 audit), t2: 2 records
    assert out["disagreement_size"] == {"challenged_debates": 2, "avg_distinct_top1": 2.0, "avg_score": 0.5}


def test_a_guests_id_never_appears_as_a_label_on_the_dashboard():
    rows = [msg("t", "ai.requests.created", 0), msg("t", "ai.results.approval", 5, decision="EDITED")]
    rows[1]["producer"] = "guest-3a7b-secret-id"
    out = summarize_ai(rows, [], None, 7)
    assert [(t["agent"], t["event_type"]) for t in out["agent_timeline"]] == [("guest", "ai.results.approval")]
    assert "guest-3a7b" not in str(out)


def test_the_median_and_slowest_are_taken_over_several_debates():
    out = summarize_ai(debate("a") + debate("b", 100) + [msg("c", "debate.round.0.opinion", 5, "matcher")], [], None, 7)
    matcher = next(t for t in out["agent_timeline"] if t["agent"] == "matcher" and t["event_type"].endswith("opinion"))
    assert matcher["n"] == 2
    assert out["challenge_count"] == 4 and out["votes"]["KEEP"] == 2


def test_nothing_stored_gives_zeros_and_nulls_not_invented_numbers():
    out = summarize_ai([], [], None, 7)
    assert (
        out["agent_timeline"] == []
        and out["challenge_count"] == 0
        and out["votes"] == {"KEEP": 0, "SWITCH": 0, "ABSTAIN": 0}
    )
    assert out["dissent_rate"] is None and out["precision_at_10"] is None and out["recall_at_10"] is None
    assert out["disagreement_size"] == {"challenged_debates": 0, "avg_distinct_top1": None, "avg_score": None}


def test_dissent_rate_is_the_share_of_finals_that_list_a_dissent():
    out = summarize_ai(
        [
            msg("t", "ai.results.final", 1, dissent=[]),
            msg("t", "ai.results.final", 2, dissent=[{"a": 1}]),
            msg("t", "ai.results.final", 3),
            msg("t", "ai.results.final", 4, dissent=[{"a": 2}]),
        ],
        [],
        None,
        7,
    )
    assert out["dissent_rate"] == 0.5


def make():
    store = MemoryStore()
    app = make_app(FakeKafka(), [], store)
    app.state.kafka_stats, app.state.clock = FakeKafkaStats(), lambda: T0
    return TestClient(app, raise_server_exceptions=False), store


def test_the_endpoint_needs_a_signed_in_caller_checks_days_and_reports_a_database_outage():
    client, store = make()
    store.ai_messages += debate("t1")
    assert client.get("/analytics/ai").status_code == 401
    ok = client.get("/analytics/ai?days=3", headers=bearer("host-1", "host"))
    assert ok.status_code == 200 and ok.json()["data"]["window_days"] == 3 and ok.json()["data"]["challenge_count"] == 2
    guest = bearer("guest-1", "guest")
    assert [client.get(f"/analytics/ai?days={d}", headers=guest).status_code for d in (0, 91, "x")] == [422, 422, 422]
    store.down = True
    assert client.get("/analytics/ai", headers=bearer("guest-1", "guest")).json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_creating_the_app_with_defaults_still_opens_no_connection():
    create_analytics_app()


@pytest.fixture
def mongo():
    from pymongo import MongoClient

    url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
    try:
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MongoDB not reachable: {exc}")
    name = f"ai_dashboard_test_{uuid.uuid4().hex}"
    db = client[name]
    yield db
    client.drop_database(name)
    client.close()


def test_the_numbers_equal_what_mongos_own_aggregation_says(mongo):
    from app.store.mongo import MongoStore

    now = datetime.now(UTC)
    rows = []
    for _ in range(5):
        task = f"task-{uuid.uuid4().hex[:6]}"
        for m in debate(task, 0):
            rows.append(
                {
                    **m,
                    "timestamp": now - timedelta(hours=2) + (m["timestamp"] - T0),
                    "idempotency_key": f"{task}-{len(rows)}",
                    "trace_id": f"trace-{task}",
                }
            )
    rows[8]["payload"]["vote"] = "SWITCH"
    rows.append(
        {**debate("old")[0], "timestamp": now - timedelta(days=30), "idempotency_key": "old-1", "trace_id": "trace-old"}
    )
    mongo["debate_messages"].insert_many(rows)
    mongo["approvals"].insert_many(
        [
            {"decision": d, "fields": {"reason_category": c} if c else {}, "created_datetime": now}
            for d, c in [("APPROVED_AS_IS", None), ("EDITED", None), ("REJECTED", "OTHER"), ("REJECTED", "WRONG_PROPERTY")]
        ]
    )
    mongo["eval_runs"].insert_many(
        [
            {"config": "benchmark_summary", "generated_at": "2026-11-01T00:00:00+00:00", "precision_at_10": 0.1,
             "recall_at_10": 0.1},
            {"config": "benchmark_summary", "generated_at": "2026-11-30T00:00:00+00:00", "precision_at_10": 0.8,
             "recall_at_10": 0.7},
            {"config": "full_debate_with_auditor", "request_id": "R-050", "precision_at_10": 1, "recall_at_10": 1},
        ]
    )
    out = summarize_ai(*MongoStore(mongo).ai_window(now, 7), 7)
    challenges = mongo["debate_messages"].count_documents(
        {"event_type": "debate.round.1.challenge", "timestamp": {"$gte": now - timedelta(days=7)}}
    )
    votes = {
        r["_id"]: r["n"]
        for r in mongo["debate_messages"].aggregate(
            [{"$match": {"event_type": "debate.round.2.vote"}}, {"$group": {"_id": "$payload.vote", "n": {"$sum": 1}}}]
        )
    }
    decisions = {
        r["_id"]: r["n"] for r in mongo["approvals"].aggregate([{"$group": {"_id": "$decision", "n": {"$sum": 1}}}])
    }
    assert out["challenge_count"] == challenges == 10
    assert out["votes"] == {
        "KEEP": votes.get("KEEP", 0),
        "SWITCH": votes.get("SWITCH", 0),
        "ABSTAIN": votes.get("ABSTAIN", 0),
    }
    assert out["approval_categories"]["decisions"] == {
        k: decisions.get(k, 0) for k in ("APPROVED_AS_IS", "EDITED", "REJECTED")
    }
    assert out["approval_categories"]["rejection_reasons"] == {"OTHER": 1, "WRONG_PROPERTY": 1}
    assert (out["precision_at_10"], out["recall_at_10"]) == (0.8, 0.7)
    assert out["dissent_rate"] == 1.0 and out["disagreement_size"]["challenged_debates"] == 5
    key = ("matcher", "debate.round.0.opinion")
    matcher = next(t for t in out["agent_timeline"] if (t["agent"], t["event_type"]) == key)
    assert matcher["n"] == 5 and matcher["median_seconds"] == 3.0
