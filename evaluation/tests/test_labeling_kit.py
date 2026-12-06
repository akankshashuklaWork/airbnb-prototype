from __future__ import annotations

import json
import re
from pathlib import Path

from evaluation.make_labeling_kit import build
from evaluation.runner import _validate_reviewer

DATA = Path(__file__).resolve().parents[1] / "data"
LABELS = Path(__file__).resolve().parents[1] / "labels"


def _embedded() -> dict:
    match = re.search(r"const DATA=(\{.*?\});\nconst KEY", build(), re.S)
    assert match
    return json.loads(match.group(1).replace("<\\/", "</"))


def test_the_page_holds_every_request_and_listing_and_matches_the_dataset():
    data = _embedded()
    pool = json.loads((DATA / "property_pool.json").read_text())
    requests = json.loads((DATA / "requests.json").read_text())
    assert data["dataset_id"] == pool["dataset_id"] == requests["dataset_id"]
    assert [p["property_id"] for p in data["properties"]] == [p["property_id"] for p in pool["properties"]]
    assert [r["request_id"] for r in data["requests"]] == [r["request_id"] for r in requests["requests"]]


def test_the_page_does_not_show_anything_that_could_steer_the_labeler():
    page = build()
    assert "synthetic_tags" not in page and "low_price_low_rating" not in page
    for path in LABELS.glob("*.json"):
        label = json.loads(path.read_text())
        for key in ("labeler_id", "adjudicator_id"):
            if key in label:
                assert f'"{label[key]}"' not in page
    for forbidden in ("relevant_property_ids", "top_choice_property_id", "raw-runs"):
        assert forbidden not in page
    assert '"constraints"' not in page


def test_an_export_in_the_page_format_passes_the_runner_validation():
    data = _embedded()
    ids = {p["property_id"] for p in data["properties"]}
    export = {
        "dataset_id": data["dataset_id"],
        "labeler_id": "someone",
        "labeled_at": "2026-12-07T10:00:00Z",
        "rankings": {
            r["request_id"]: [p["property_id"] for p in data["properties"] if p["city"] == r["city"]][:10]
            for r in data["requests"]
        },
    }
    labeler, _, rankings = _validate_reviewer(
        export, "reviewer_c", data["dataset_id"], {r["request_id"] for r in data["requests"]}, ids
    )
    assert labeler == "someone" and len(rankings) == 50
