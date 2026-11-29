from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.harness.why_not_check import check, runner_up, verify
from test_why_not import TASK, stored_rows, world


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, field, direction):
        self.rows = sorted(self.rows, key=lambda row: row.get(field), reverse=direction < 0)
        return self

    def __iter__(self):
        return iter(self.rows)


class Collection:
    def __init__(self, rows):
        self.rows = rows

    @staticmethod
    def _match(row, query):
        for key, expected in query.items():
            if isinstance(expected, dict) and "$ne" in expected:
                if row.get(key) == expected["$ne"]:
                    return False
            elif isinstance(expected, dict) and "$in" in expected:
                if row.get(key) not in expected["$in"]:
                    return False
            elif row.get(key) != expected:
                return False
        return True

    def find(self, query, projection=None):
        return Cursor([deepcopy(row) for row in self.rows if self._match(row, query)])

    def find_one(self, query, projection=None):
        return next((deepcopy(row) for row in self.rows if self._match(row, query)), None)


def database(runner="p-close", extra_tasks=0):
    pool, features = world()
    rows = stored_rows(pool, features)
    final = rows[-1]["payload"]
    final["runner_up_property_id"] = runner
    tasks = [{
        **TASK,
        "pool_id": pool["pool_id"],
        "result_message_id": "ai.results.final-task-why-1",
        "created_datetime": datetime(2027, 1, 1, tzinfo=UTC),
    }]
    for index in range(extra_tasks):
        tasks.append({
            "task_id": f"task-empty-{index}",
            "trace_id": f"trace-empty-{index}",
            "pool_id": "pool-missing",
            "result_message_id": "x",
            "created_datetime": datetime(2027, 1, 1, tzinfo=UTC) + timedelta(seconds=index + 1),
        })
    messages = [{**row, "task_id": TASK["task_id"], "seq": seq} for seq, row in enumerate(rows, start=1)]
    return {
        "ai_tasks": Collection(tasks),
        "debate_messages": Collection(messages),
        "property_pools": Collection([pool]),
        "property_features": Collection(list(features.values())),
    }, pool, features, rows


def test_check_confirms_deltas_recompute_and_flips_for_the_runner_up():
    db, *_ = database()
    result = check(db, limit=10)
    assert result["summary"] == {
        "runner_ups_checked": 1,
        "tasks_skipped_without_runner_up": 0,
        "deltas_match": 1,
        "recomputed_matches_stored": 1,
        "runner_ups_with_a_flip": 1,
        "flips_found": 1,
        "flips_confirmed": 1,
        "problems": 0,
    }
    flip = result["reports"][0]["flips"][0]
    assert flip == {
        "change": "nightly_price",
        "factor": "nightly_price",
        "needed_change": "lower the nightly price from $115.00 to $97.00",
        "from": 115.0,
        "to": 97.0,
        "rank_after_change": 1,
        "rank_one_step_less": 2,
        "smallest_step": True,
        "confirmed": True,
    }


def test_check_reports_every_flip_kind_and_skips_tasks_without_data():
    db, pool, features, rows = database(extra_tasks=2)
    result = check(db, limit=10)
    assert result["summary"]["tasks_skipped_without_runner_up"] == 2
    for property_id, kind in (("p-noamen", "amenities"), ("p-risky", "risk_signal")):
        report = verify(TASK, pool, rows, features, property_id)
        assert report["problems"] == []
        assert kind in {flip["change"] for flip in report["flips"]}
        assert all(flip["confirmed"] for flip in report["flips"])


def test_check_flags_a_stored_score_that_no_longer_matches():
    db, pool, features, rows = database()
    tampered = deepcopy(rows)
    opinion = next(row["payload"] for row in tampered if row["payload"].get("agent") == "matcher")
    for row in opinion["ranking"]:
        if row["property_id"] == "p-close":
            row["score"] = round(row["score"] + 0.01, 6)
    report = verify(TASK, pool, tampered, features, "p-close")
    assert report["deltas_match"] is False
    assert "matcher factor deltas do not add up to its score delta" in report["problems"]
    assert "recomputed scores differ from the stored opinions" in report["problems"]


def test_runner_up_falls_back_to_the_second_ranked_property():
    _, pool, features, rows = database()
    final = dict(rows[-1]["payload"], runner_up_property_id=None)
    assert runner_up(final, rows) == "p-close"
    assert runner_up(dict(final, recommended_property_id=None), rows) is None
