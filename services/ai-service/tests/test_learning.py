from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

import pytest

pytest.importorskip("fastapi")

from app.config import Settings
from app.events.publisher import KafkaEventPublisher
from app.main import create_ai_app
from app.store.learning import VersionConflict, VersionNotFound
from fakes import FakeKafka, MemoryTaskStore
from fastapi.testclient import TestClient
from platform_kit.producer import ValidatingProducer
from test_requests import SETTINGS, TEXT, bearer
from test_results_stream import add


class MemoryLearningStore:
    def __init__(self):
        self.feedback: list[dict[str, Any]] = []
        self.versions: dict[str, dict[str, Any]] = {}

    def ensure_indexes(self):
        return None

    def save_feedback(self, feedback):
        self.feedback.append(dict(feedback))

    def list_versions(self):
        return [deepcopy(version) for version in self.versions.values()]

    def add_candidate(self, version):
        self.versions[version["version_id"]] = deepcopy(version)

    def promote(self, version_id):
        if version_id not in self.versions:
            raise VersionNotFound(version_id)
        candidate = self.versions[version_id]
        if candidate["status"] != "CANDIDATE":
            raise VersionConflict("Only a candidate version can be promoted")
        if not all(name in candidate.get("evaluation", {}) for name in ("candidate", "previous", "baseline")):
            raise VersionConflict("A candidate must be evaluated against the previous version and baseline")
        current = next(
            (version for version in self.versions.values()
             if version["agent"] == candidate["agent"] and version["status"] == "ACTIVE"),
            None,
        )
        if current:
            current["status"] = "SUPERSEDED"
            current["superseded_by"] = version_id
            candidate["previous_version_id"] = current["version_id"]
        candidate["status"] = "ACTIVE"
        candidate["review_decision"] = "ACCEPTED"
        candidate["promoted_datetime"] = datetime.now(UTC)
        return deepcopy(candidate)

    def rollback(self, version_id):
        if version_id not in self.versions:
            raise VersionNotFound(version_id)
        current = self.versions[version_id]
        if current["status"] != "ACTIVE" or "previous_version_id" not in current:
            raise VersionConflict("The active version has no previous version to restore")
        previous = self.versions[current["previous_version_id"]]
        if previous["status"] != "SUPERSEDED":
            raise VersionConflict("The previous version is not available for rollback")
        current["status"] = "ROLLED_BACK"
        previous["status"] = "ACTIVE"
        previous.pop("superseded_by", None)
        return deepcopy(previous)


def make(token="reviewer-secret"):
    settings = Settings(jwt_secret=SETTINGS.jwt_secret, ai_reviewer_token=token)
    tasks, learning = MemoryTaskStore(), MemoryLearningStore()
    publisher = KafkaEventPublisher(ValidatingProducer("unused", "ai-service", producer=FakeKafka()))
    client = TestClient(
        create_ai_app(publisher, settings, tasks, lambda _row: None, learning=learning),
        raise_server_exceptions=False,
    )
    response = client.post(
        "/ai/requests",
        json={"request_text": TEXT},
        headers={"Idempotency-Key": "learning-key-1", **bearer()},
    )
    task_id = response.json()["data"]["task_id"]
    return client, tasks, learning, task_id


def candidate(version_id="matcher-v2", status="CANDIDATE", evaluation=True):
    row = {
        "version_id": version_id,
        "agent": "matcher",
        "weights": {"fit": 0.8, "price": 0.2},
        "status": status,
        "created_datetime": datetime.now(UTC),
    }
    if evaluation:
        row["evaluation"] = {
            "candidate": {"accuracy": 0.8, "latency_ms": 45, "approval_rate": 0.7},
            "previous": {"accuracy": 0.65, "latency_ms": 42, "approval_rate": 0.55},
            "baseline": {"accuracy": 0.6, "latency_ms": 40, "approval_rate": 0.5},
        }
    return row


def test_feedback_stores_owner_trace_recommendation_decision_and_reason():
    client, tasks, learning, task_id = make()
    add(tasks, task_id, 1, "ai.results.final", 1, recommended_property_id="property-0001")
    response = client.post(
        f"/ai/tasks/{task_id}/feedback",
        json={"label": "INCORRECT", "note": "The property misses parking"},
        headers=bearer(),
    )
    assert response.status_code == 200
    assert len(learning.feedback) == 1
    feedback = learning.feedback[0]
    assert feedback["trace_id"] == tasks.rows[task_id]["trace_id"]
    assert feedback["recommendation"] == "property-0001"
    assert feedback["decision"] == "INCORRECT"
    assert feedback["reason"] == "The property misses parking"


def test_feedback_requires_ownership_valid_body_and_a_final_recommendation():
    client, _, learning, task_id = make()
    assert client.post(f"/ai/tasks/{task_id}/feedback", json={"label": "HELPFUL"}, headers=bearer()).status_code == 409
    assert client.post(
        f"/ai/tasks/{task_id}/feedback",
        json={"label": "HELPFUL"},
        headers=bearer("guest-2"),
    ).json()["error"]["code"] == "NOT_OWNER"
    assert client.post(
        f"/ai/tasks/{task_id}/feedback",
        json={"label": "BAD"},
        headers=bearer(),
    ).status_code == 422
    assert learning.feedback == []


def test_version_routes_require_reviewer_token_and_handle_unconfigured_auth():
    client, _, _, _ = make()
    assert client.get("/ai/versions").status_code == 403
    assert client.get("/ai/versions", headers={"X-Reviewer-Token": "wrong"}).status_code == 403
    assert client.get("/ai/versions", headers={"X-Reviewer-Token": "reviewer-secret"}).status_code == 200
    unconfigured, _, _, _ = make(token=None)
    response = unconfigured.get("/ai/versions")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"


def test_manual_promotion_keeps_the_previous_version_and_rollback_restores_it():
    client, _, learning, _ = make()
    learning.versions["matcher-v1"] = {
        "version_id": "matcher-v1",
        "agent": "matcher",
        "weights": {"fit": 0.7, "price": 0.3},
        "status": "ACTIVE",
    }
    learning.add_candidate(candidate())
    reviewer = {"X-Reviewer-Token": "reviewer-secret"}
    promoted = client.post("/ai/versions/matcher-v2/promote", headers=reviewer)
    assert promoted.status_code == 200
    assert promoted.json()["data"]["version"]["status"] == "ACTIVE"
    assert promoted.json()["data"]["version"]["review_decision"] == "ACCEPTED"
    assert learning.versions["matcher-v1"]["status"] == "SUPERSEDED"
    restored = client.post("/ai/versions/matcher-v2/rollback", headers=reviewer)
    assert restored.status_code == 200
    assert restored.json()["data"]["version"]["version_id"] == "matcher-v1"
    assert learning.versions["matcher-v2"]["status"] == "ROLLED_BACK"
    assert learning.versions["matcher-v1"]["status"] == "ACTIVE"


def test_promotion_rejects_missing_evaluation_and_unknown_versions():
    client, _, learning, _ = make()
    reviewer = {"X-Reviewer-Token": "reviewer-secret"}
    learning.add_candidate(candidate("matcher-v2", evaluation=False))
    missing_metrics = client.post("/ai/versions/matcher-v2/promote", headers=reviewer)
    assert missing_metrics.status_code == 409
    assert client.post("/ai/versions/unknown/promote", headers=reviewer).status_code == 404
    assert client.post("/ai/versions/unknown/rollback", headers=reviewer).status_code == 404


def test_candidate_listing_is_reviewer_only():
    client, _, learning, _ = make()
    learning.add_candidate(candidate())
    assert client.get("/ai/versions", headers={"X-Reviewer-Token": "reviewer-secret"}).json()["data"]["versions"][0][
        "version_id"
    ] == "matcher-v2"
