from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.harness.debate_check import audit_command, debate_window, summarize
from test_concurrent_debates import run_concurrent_debates, scenario


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, field, direction):
        self.rows = sorted(self.rows, key=lambda row: row.get(field), reverse=direction < 0)
        return self

    def limit(self, count):
        return self.rows[:count]

    def __iter__(self):
        return iter(self.rows)


class Collection:
    def __init__(self, rows):
        self.rows = rows

    def _match(self, row, query):
        for key, expected in query.items():
            if key == "$or":
                if not any(self._match(row, part) for part in expected):
                    return False
            elif isinstance(expected, dict) and "$ne" in expected:
                if row.get(key) == expected["$ne"]:
                    return False
            elif row.get(key) != expected:
                return False
        return True

    def find(self, query, projection=None):
        return Cursor([deepcopy(row) for row in self.rows if self._match(row, query)])

    def find_one(self, query, projection=None):
        return next((deepcopy(row) for row in self.rows if self._match(row, query)), None)


def stored_database():
    now = datetime.now(UTC)
    tasks, pools, features = scenario(now)
    world, bus = run_concurrent_debates(tasks, pools, features)
    assert bus.errors == []
    stored_tasks = []
    for index, task in enumerate(tasks):
        final = next(
            row for row in world.rows
            if row["task_id"] == task["task_id"] and row["event_type"] == "ai.results.final"
        )
        stored_tasks.append({
            **task,
            "state": "AWAITING_APPROVAL",
            "result_message_id": final["idempotency_key"],
            "created_datetime": now + timedelta(seconds=index),
        })
    rows = [{**row, "timestamp": now} for row in world.rows]
    return {
        "ai_tasks": Collection(stored_tasks),
        "property_pools": Collection(pools),
        "debate_messages": Collection(rows),
    }, tasks


def test_audit_command_checks_the_most_recent_decided_tasks_and_all_replay():
    database, tasks = stored_database()
    result = audit_command(database, [], recent=50)
    assert result["summary"] == {"tasks_checked": 3, "isolated": 3, "replayed": 3, "replay_matches": 3}
    assert [item["task_id"] for item in result["reports"]] == [task["task_id"] for task in reversed(tasks)]


def test_audit_command_reports_a_contaminated_trace():
    database, tasks = stored_database()
    target, other = tasks[0], tasks[2]
    foreign = next(
        row for row in database["debate_messages"].rows
        if row["task_id"] == other["task_id"] and row["event_type"] == "debate.round.2.vote"
    )
    forged = deepcopy(foreign)
    forged.update({
        "task_id": target["task_id"],
        "trace_id": target["trace_id"],
        "idempotency_key": f"debate.round.2.vote-{target['task_id']}-contamination",
    })
    forged["payload"]["task_id"] = target["task_id"]
    database["debate_messages"].rows.append(forged)
    result = audit_command(database, [target["task_id"]], recent=50)
    report = result["reports"][0]
    codes = {item["code"] for item in report["violations"]}
    assert "PROPERTY_FOREIGN" in codes
    assert "DUPLICATE_VOTE" in codes
    assert report["replay"]["matches"] is True
    assert result["summary"] == {"tasks_checked": 1, "isolated": 0, "replayed": 1, "replay_matches": 1}


def test_unknown_task_is_reported_as_missing():
    database, tasks = stored_database()
    result = audit_command(database, ["task-does-not-exist"], recent=50)
    assert result["reports"][0]["violations"] == [{"code": "TASK_MISSING"}]
    assert result["summary"]["isolated"] == 0


def test_summary_counts_and_debate_window():
    reports = [
        {"isolated": True, "replay": {"matches": True}},
        {"isolated": False, "replay": {"matches": False}},
        {"isolated": True, "replay": None},
    ]
    assert summarize(reports) == {"tasks_checked": 3, "isolated": 2, "replayed": 2, "replay_matches": 1}
    start = datetime(2027, 1, 1, tzinfo=UTC)
    rows = [{"timestamp": start + timedelta(seconds=2)}, {"timestamp": start}, {"timestamp": "bad"}]
    assert debate_window(rows) == (start, start + timedelta(seconds=2))
    assert debate_window([]) is None
