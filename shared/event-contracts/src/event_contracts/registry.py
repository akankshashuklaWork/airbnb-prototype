"""Loads topics.yaml and payloads.yaml and turns the payload DSL into JSON Schemas.

Why a DSL? Five people must keep ~25 payload schemas consistent with docs/kafka-event-contracts.md. One compact,
readable file (payloads.yaml) is easier to review in a PR than 25 hand-written JSON Schema files.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

CONTRACT_DIR = Path(__file__).resolve().parents[2]  # shared/event-contracts

DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"
TS_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$"
DLQ_SUFFIX = ".dlq"

_NUM = r"-?\d+(?:\.\d+)?"
_RANGE = re.compile(rf"^(int|num)\[({_NUM})?\.\.({_NUM})?\]$")
_ENUM = re.compile(r"^enum\[(.+)\]$")

# Payload of a dead-letter record (docs/kafka-event-contracts.md §6)
DLQ_PAYLOAD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "source_topic", "source_partition", "source_offset", "consumer_group",
        "attempts", "failure_class", "failure_reason", "original_message",
    ],
    "additionalProperties": False,
    "properties": {
        "source_topic": {"type": "string", "minLength": 1},
        "source_partition": {"type": "integer", "minimum": 0},
        "source_offset": {"type": "integer", "minimum": 0},
        "consumer_group": {"type": "string", "minLength": 1},
        "attempts": {"type": "integer", "minimum": 1},
        "failure_class": {"enum": ["PERMANENT", "TRANSIENT_EXHAUSTED"]},
        "failure_reason": {"type": "string", "minLength": 1},
        "original_message": {"type": "string"},
    },
}


@dataclass(frozen=True)
class TopicSpec:
    name: str
    key: str  # "trace_id" or "payload.<field>"
    partitions: int


@dataclass(frozen=True)
class Registry:
    topics: dict[str, TopicSpec]
    payload_specs: dict[str, dict[str, str]]
    payload_validators: dict[str, Draft202012Validator]
    date_fields: dict[str, tuple[str, ...]]
    dlq_validator: Draft202012Validator
    defaults: dict[str, Any]
    dlq_partitions: int

    def is_dlq_topic(self, topic: str) -> bool:
        return topic.endswith(DLQ_SUFFIX)

    def topic_for_event_type(self, event_type: str) -> str | None:
        """Longest registered topic that equals the event type or is a dotted prefix of it."""
        best = None
        for name in self.topics:
            if event_type == name or event_type.startswith(name + "."):
                if best is None or len(name) > len(best):
                    best = name
        return best


def dlq_topic(topic: str) -> str:
    return topic + DLQ_SUFFIX


def parse_field(spec: str) -> tuple[dict[str, Any], bool, bool]:
    """Translate one DSL field spec into (json_schema, is_required, is_date)."""
    spec = str(spec).strip()
    optional = spec.endswith("?")
    base = spec[:-1] if optional else spec
    is_date = False

    if base == "str":
        schema: dict[str, Any] = {"type": "string", "minLength": 1}
    elif base == "bool":
        schema = {"type": "boolean"}
    elif base == "int":
        schema = {"type": "integer"}
    elif base == "num":
        schema = {"type": "number"}
    elif base == "date":
        schema, is_date = {"type": "string", "pattern": DATE_PATTERN}, True
    elif base == "ts":
        schema = {"type": "string", "pattern": TS_PATTERN}
    elif base == "obj":
        schema = {"type": "object"}
    elif base == "arr":
        schema = {"type": "array"}
    elif base == "arr[str]":
        schema = {"type": "array", "items": {"type": "string"}}
    elif (m := _RANGE.match(base)):
        kind, lo, hi = m.groups()
        cast = int if kind == "int" else float
        schema = {"type": "integer" if kind == "int" else "number"}
        if lo is not None:
            schema["minimum"] = cast(lo)
        if hi is not None:
            schema["maximum"] = cast(hi)
    elif (m := _ENUM.match(base)):
        schema = {"enum": m.group(1).split("|")}
    else:
        raise ValueError(f"Unknown payload field spec: {spec!r}")

    if optional:
        schema = {"anyOf": [schema, {"type": "null"}]}
    return schema, not optional, is_date


def build_payload_schema(fields: dict[str, str]) -> tuple[dict[str, Any], tuple[str, ...]]:
    properties: dict[str, Any] = {}
    required: list[str] = []
    date_fields: list[str] = []
    for name, spec in fields.items():
        schema, is_required, is_date = parse_field(spec)
        properties[name] = schema
        if is_required:
            required.append(name)
        if is_date:
            date_fields.append(name)
    return (
        {"type": "object", "required": required, "properties": properties, "additionalProperties": False},
        tuple(date_fields),
    )


def load_registry(contract_dir: Path = CONTRACT_DIR) -> Registry:
    topics_doc = yaml.safe_load((contract_dir / "topics.yaml").read_text(encoding="utf-8"))
    payload_doc = yaml.safe_load((contract_dir / "payloads.yaml").read_text(encoding="utf-8"))

    defaults = topics_doc.get("defaults", {})
    default_partitions = int(defaults.get("partitions", 3))
    topics = {
        name: TopicSpec(name=name, key=str(spec["key"]), partitions=int(spec.get("partitions", default_partitions)))
        for name, spec in topics_doc["topics"].items()
    }

    validators: dict[str, Draft202012Validator] = {}
    date_fields: dict[str, tuple[str, ...]] = {}
    specs: dict[str, dict[str, str]] = {}
    for event_type, fields in payload_doc.items():
        schema, dates = build_payload_schema(fields)
        Draft202012Validator.check_schema(schema)
        validators[event_type] = Draft202012Validator(schema)
        date_fields[event_type] = dates
        specs[event_type] = dict(fields)

    for event_type in specs:
        owner = max((t for t in topics if event_type == t or event_type.startswith(t + ".")), key=len, default=None)
        if owner is None:
            raise ValueError(f"payloads.yaml: event type {event_type!r} does not belong to any topic in topics.yaml")

    return Registry(
        topics=topics,
        payload_specs=specs,
        payload_validators=validators,
        date_fields=date_fields,
        dlq_validator=Draft202012Validator(DLQ_PAYLOAD_SCHEMA),
        defaults=defaults,
        dlq_partitions=int(topics_doc.get("dlq", {}).get("partitions", 1)),
    )


@lru_cache(maxsize=1)
def get_registry() -> Registry:
    return load_registry()
