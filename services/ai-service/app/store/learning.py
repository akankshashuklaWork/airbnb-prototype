from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Protocol


class VersionNotFound(Exception):
    pass


class VersionConflict(Exception):
    pass


class LearningStore(Protocol):
    def ensure_indexes(self) -> None: ...
    def save_feedback(self, feedback: dict[str, Any]) -> None: ...
    def list_versions(self) -> list[dict[str, Any]]: ...
    def add_candidate(self, version: dict[str, Any]) -> None: ...
    def promote(self, version_id: str) -> dict[str, Any]: ...
    def rollback(self, version_id: str) -> dict[str, Any]: ...


class MongoLearningStore:
    def __init__(self, database):
        self.feedback = database["feedback"]
        self.versions = database["agent_versions"]

    def ensure_indexes(self) -> None:
        self.feedback.create_index("trace_id")
        self.feedback.create_index([("decision", 1), ("created_datetime", -1)])
        self.versions.create_index("version_id", unique=True)
        self.versions.create_index([("agent", 1), ("status", 1)])
        self.versions.create_index(
            "agent",
            unique=True,
            partialFilterExpression={"status": "ACTIVE"},
            name="one_active_version_per_agent",
        )

    def save_feedback(self, feedback: dict[str, Any]) -> None:
        self.feedback.insert_one(dict(feedback))

    def list_versions(self) -> list[dict[str, Any]]:
        return list(self.versions.find({}, {"_id": 0}).sort("created_datetime", -1))

    def add_candidate(self, version: dict[str, Any]) -> None:
        if version.get("status") != "CANDIDATE" or not version.get("evaluation"):
            raise VersionConflict("A version candidate must include evaluation results and CANDIDATE status")
        self.versions.insert_one(dict(version))

    def _version(self, version_id: str) -> dict[str, Any]:
        version = self.versions.find_one({"version_id": version_id}, {"_id": 0})
        if version is None:
            raise VersionNotFound(version_id)
        return version

    def promote(self, version_id: str) -> dict[str, Any]:
        from pymongo.errors import PyMongoError

        candidate = self._version(version_id)
        if candidate.get("status") != "CANDIDATE":
            raise VersionConflict("Only a candidate version can be promoted")
        evaluation = candidate.get("evaluation", {})
        if not all(name in evaluation for name in ("candidate", "previous", "baseline")):
            raise VersionConflict("A candidate must be evaluated against the previous version and baseline")
        current = self.versions.find_one({"agent": candidate["agent"], "status": "ACTIVE"}, {"_id": 0})
        previous_id = current["version_id"] if current else None
        if current:
            changed = self.versions.update_one(
                {"version_id": previous_id, "status": "ACTIVE"},
                {"$set": {"status": "SUPERSEDED", "superseded_by": version_id}},
            )
            if changed.modified_count != 1:
                raise VersionConflict("The active version changed during promotion")
        now = datetime.now(UTC)
        fields = {
            "status": "ACTIVE",
            "review_decision": "ACCEPTED",
            "reviewed_datetime": now,
            "promoted_datetime": now,
        }
        if previous_id:
            fields["previous_version_id"] = previous_id
        try:
            changed = self.versions.update_one(
                {"version_id": version_id, "status": "CANDIDATE"},
                {"$set": fields},
            )
        except PyMongoError:
            if current:
                self.versions.update_one(
                    {"version_id": previous_id, "status": "SUPERSEDED", "superseded_by": version_id},
                    {"$set": {"status": "ACTIVE"}, "$unset": {"superseded_by": ""}},
                )
            raise
        if changed.modified_count != 1:
            if current:
                self.versions.update_one(
                    {"version_id": previous_id, "status": "SUPERSEDED", "superseded_by": version_id},
                    {"$set": {"status": "ACTIVE"}, "$unset": {"superseded_by": ""}},
                )
            raise VersionConflict("The candidate changed during promotion")
        return self._version(version_id)

    def rollback(self, version_id: str) -> dict[str, Any]:
        from pymongo.errors import PyMongoError

        current = self._version(version_id)
        if current.get("status") != "ACTIVE":
            raise VersionConflict("Rollback must target the currently active version")
        previous_id = current.get("previous_version_id")
        if not previous_id:
            raise VersionConflict("The active version has no previous version to restore")
        previous = self._version(previous_id)
        if previous.get("status") != "SUPERSEDED":
            raise VersionConflict("The previous version is not available for rollback")
        changed = self.versions.update_one(
            {"version_id": version_id, "status": "ACTIVE"},
            {"$set": {"status": "ROLLED_BACK", "rolled_back_datetime": datetime.now(UTC)}},
        )
        if changed.modified_count != 1:
            raise VersionConflict("The active version changed during rollback")
        try:
            changed = self.versions.update_one(
                {"version_id": previous_id, "status": "SUPERSEDED"},
                {"$set": {"status": "ACTIVE"}, "$unset": {"superseded_by": ""}},
            )
        except PyMongoError:
            self.versions.update_one(
                {"version_id": version_id, "status": "ROLLED_BACK"},
                {"$set": {"status": "ACTIVE"}, "$unset": {"rolled_back_datetime": ""}},
            )
            raise
        if changed.modified_count != 1:
            self.versions.update_one(
                {"version_id": version_id, "status": "ROLLED_BACK"},
                {"$set": {"status": "ACTIVE"}, "$unset": {"rolled_back_datetime": ""}},
            )
            raise VersionConflict("The previous version changed during rollback")
        return self._version(previous_id)
