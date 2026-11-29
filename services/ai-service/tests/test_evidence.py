from __future__ import annotations

import pytest
from app.agents.evidence import MongoDebateEvidenceReader
from platform_kit import PermanentError, TransientError


class Messages:
    def __init__(self, rows):
        self.rows = rows
        self.query = None

    def find(self, query, projection):
        self.query = query
        return [
            row for row in self.rows
            if row["idempotency_key"] in query["idempotency_key"]["$in"]
            and row["task_id"] == query["task_id"]
            and row["trace_id"] == query["trace_id"]
        ]


class Database:
    def __init__(self, rows):
        self.messages = Messages(rows)

    def __getitem__(self, name):
        assert name == "debate_messages"
        return self.messages


def test_evidence_reader_requires_every_reference_to_belong_to_the_same_task_and_trace():
    rows = [{
        "idempotency_key": "opinion-1",
        "task_id": "task-1",
        "trace_id": "trace-1",
        "event_type": "debate.round.0.opinion",
    }]
    reader = MongoDebateEvidenceReader(Database(rows))

    result = reader.get_messages("task-1", "trace-1", ["opinion-1"])

    assert result == rows


def test_evidence_reader_retries_until_the_recorder_has_saved_referenced_messages():
    reader = MongoDebateEvidenceReader(Database([]))

    with pytest.raises(TransientError):
        reader.get_messages("task-1", "trace-1", ["opinion-1"])


def test_evidence_reader_does_not_cross_task_or_trace_boundaries():
    rows = [{
        "idempotency_key": "opinion-1",
        "task_id": "task-2",
        "trace_id": "trace-2",
        "event_type": "debate.round.0.opinion",
    }]
    reader = MongoDebateEvidenceReader(Database(rows))

    with pytest.raises(TransientError):
        reader.get_messages("task-1", "trace-1", ["opinion-1"])


def test_evidence_reader_rejects_empty_references():
    reader = MongoDebateEvidenceReader(Database([]))

    with pytest.raises(PermanentError):
        reader.get_messages("task-1", "trace-1", [])
