from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
TEMPLATE_DIR = ROOT / "templates"
DATASET_VERSION = "us37-v1"
SEED = 3701
PROPERTY_COUNT = 200
REQUEST_COUNT = 50
CITIES = (
    ("San Jose", "CA"),
    ("San Francisco", "CA"),
    ("Austin", "TX"),
    ("Seattle", "WA"),
    ("Denver", "CO"),
)
CATEGORIES = ("city_visit", "family", "work_trip", "outdoors", "budget")
PROPERTY_TYPES = ("APARTMENT", "HOUSE", "CONDO", "ROOM", "CABIN", "LOFT")
AMENITIES = (
    "wifi",
    "kitchen",
    "parking",
    "pool",
    "air_conditioning",
    "workspace",
    "washer",
    "pet_friendly",
    "heating",
    "gym",
    "balcony",
)
NEIGHBORHOODS = ("Downtown", "Arts District", "Quiet Residential", "Trailside", "University District")


def _stable_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def dataset_id_for(properties: list[dict[str, Any]], requests: list[dict[str, Any]]) -> str:
    digest = hashlib.sha256(_stable_json({"properties": properties, "requests": requests})).hexdigest()
    return f"{DATASET_VERSION}-{digest[:16]}"


def generate_properties() -> list[dict[str, Any]]:
    rng = random.Random(SEED)
    properties = []
    for index in range(PROPERTY_COUNT):
        city, state = CITIES[index % len(CITIES)]
        local_index = index // len(CITIES)
        tension = local_index % 20
        if tension == 0:
            nightly_price = round(rng.uniform(45, 80), 2)
            rating = round(rng.uniform(2.5, 3.4), 1)
            review_count = rng.randint(8, 40)
            tags = ["low_price_low_rating"]
        elif tension == 1:
            nightly_price = round(rng.uniform(90, 220), 2)
            rating = round(rng.uniform(4.7, 5.0), 1)
            review_count = rng.randint(1, 6)
            tags = ["high_rating_few_reviews"]
        else:
            nightly_price = round(rng.uniform(75, 420), 2)
            rating = round(rng.uniform(3.2, 4.9), 1)
            review_count = rng.randint(7, 240)
            tags = []

        capacity = rng.choice((1, 2, 2, 3, 4, 4, 5, 6, 8))
        neighborhood = NEIGHBORHOODS[(local_index + index // 17) % len(NEIGHBORHOODS)]
        amenities = set(rng.sample(AMENITIES, rng.randint(3, 7)))
        amenities.add("wifi")
        if capacity >= 4 and rng.random() < 0.75:
            amenities.add("kitchen")
        properties.append(
            {
                "property_id": f"P-{index + 1:04d}",
                "city": city,
                "state": state,
                "neighborhood": neighborhood,
                "property_type": PROPERTY_TYPES[(index * 7 + local_index) % len(PROPERTY_TYPES)],
                "nightly_price": nightly_price,
                "rating": rating,
                "review_count": review_count,
                "max_guests": capacity,
                "amenities": sorted(amenities),
                "outdoor_access": neighborhood == "Trailside" or (index % 9 == 0),
                "synthetic_tags": tags,
            }
        )
    return properties


def _request_text(category: str, city: str, guests: int, budget: int, index: int) -> tuple[str, dict[str, Any]]:
    if category == "city_visit":
        neighborhood = NEIGHBORHOODS[index % len(NEIGHBORHOODS)]
        return (
            f"I'm visiting {city} for museums and restaurants with {guests} guests. "
            f"Keep it under ${budget} a night and prefer somewhere near {neighborhood}.",
            {"city": city, "guests": guests, "max_price_per_night": budget, "neighborhood": neighborhood},
        )
    if category == "family":
        return (
            f"We're taking a family trip to {city} with {guests} guests. "
            f"We need a kitchen and a place under ${budget} per night.",
            {"city": city, "guests": guests, "max_price_per_night": budget, "required_amenities": ["kitchen"]},
        )
    if category == "work_trip":
        return (
            f"I need a quiet work stay in {city} for {guests} guest(s), with Wi-Fi and a workspace. "
            f"My limit is ${budget} per night.",
            {
                "city": city,
                "guests": guests,
                "max_price_per_night": budget,
                "required_amenities": ["wifi", "workspace"],
                "preferred_neighborhood": "Quiet Residential",
            },
        )
    if category == "outdoors":
        return (
            f"I'm planning an outdoor weekend near {city} for {guests} guests. "
            f"Please find trail access and parking for less than ${budget} a night.",
            {
                "city": city,
                "guests": guests,
                "max_price_per_night": budget,
                "required_amenities": ["parking"],
                "outdoor_access": True,
            },
        )
    return (
        f"I'm on a tight budget in {city} for {guests} guest(s). "
        f"Find the best-rated stay you can under ${budget} per night.",
        {"city": city, "guests": guests, "max_price_per_night": budget, "sort_preference": "rating"},
    )


def generate_requests() -> list[dict[str, Any]]:
    requests = []
    for index in range(REQUEST_COUNT):
        category = CATEGORIES[index % len(CATEGORIES)]
        city, _ = CITIES[(index * 3 + index // len(CATEGORIES)) % len(CITIES)]
        guests = 2 + (index % 4) if category == "family" else 1 + (index % 4)
        budget = 110 + (index % 8) * 35
        prompt, constraints = _request_text(category, city, guests, budget, index)
        requests.append(
            {
                "request_id": f"R-{index + 1:03d}",
                "category": category,
                "prompt": prompt,
                "constraints": constraints,
            }
        )
    return requests


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


def generate_dataset(output_dir: Path = DATA_DIR, template_dir: Path = TEMPLATE_DIR) -> str:
    properties = generate_properties()
    requests = generate_requests()
    dataset_id = dataset_id_for(properties, requests)
    _write_json(
        output_dir / "property_pool.json",
        {"schema_version": 1, "dataset_version": DATASET_VERSION, "dataset_id": dataset_id, "properties": properties},
    )
    _write_json(
        output_dir / "requests.json",
        {"schema_version": 1, "dataset_version": DATASET_VERSION, "dataset_id": dataset_id, "requests": requests},
    )
    request_ids = [request["request_id"] for request in requests]
    for reviewer in ("reviewer_a", "reviewer_b"):
        _write_json(
            template_dir / f"{reviewer}.template.json",
            {
                "schema_version": 1,
                "dataset_id": dataset_id,
                "labeler_id": "",
                "labeled_at": "",
                "rankings": {request_id: [] for request_id in request_ids},
            },
        )
    _write_json(
        template_dir / "adjudication.template.json",
        {
            "schema_version": 1,
            "dataset_id": dataset_id,
            "adjudicator_id": "",
            "adjudicated_at": "",
            "requests": {
                request_id: {
                    "relevant_property_ids": [],
                    "top_choice_property_id": "",
                    "note": "",
                }
                for request_id in request_ids
            },
        },
    )
    return dataset_id


if __name__ == "__main__":
    print(generate_dataset())
