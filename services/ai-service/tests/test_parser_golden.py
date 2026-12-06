"""REQ-AI-02: the golden set (20 requests, full expected JSON) and the budget-versus-length regression."""

from __future__ import annotations

import json

import httpx
import pytest
from app.agents.requirements import OllamaParser, parse_request, parse_rules
from golden_scoring import load_golden, score

FIELDS = {
    "city",
    "check_in",
    "check_out",
    "nights",
    "guests",
    "max_price_per_night",
    "min_rating",
    "required_amenities",
    "property_types",
    "soft_preferences",
}


def test_the_golden_file_has_twenty_requests_each_with_every_field():
    golden = load_golden()
    assert len(golden) == 20
    assert len({case["id"] for case in golden}) == 20
    assert all(set(case["expected"]) == FIELDS for case in golden)


def test_rules_fallback_parses_the_golden_set_exactly():
    """The requirement asks for at least 15 of 20 with the rules alone; the deterministic parser should lose none."""
    correct, records = score(lambda text: parse_request(text, None))
    assert correct >= 15, [record for record in records if record["wrong"]]
    assert correct == 20, [record for record in records if record["wrong"]]


@pytest.mark.parametrize(
    "text",
    [
        "a 2 night stay in Austin for 2 guests",
        "3 night stay in Boston for 2 guests",
        "a 2-night stay in Rome for 2 guests",
        "2 nights in Rome for 2 guests",
        "Rome for 2 guests, 10 night stay",
    ],
)
def test_a_length_of_stay_is_never_read_as_a_nightly_price(text):
    assert parse_rules(text).requirements.max_price_per_night is None


@pytest.mark.parametrize(
    ("text", "price"),
    [
        ("Rome for 2 guests under $150 a night", 150.0),
        ("Rome for 2 guests, $145 per night", 145.0),
        ("Rome for 2 guests up to 200/night", 200.0),
        ("Rome for 2 guests, 100 a night", 100.0),
        ("Rome for 2 guests, 150 dollars per night", 150.0),
        ("Rome for 2 guests, budget 300 per night", 300.0),
        ("Rome for 2 guests, $90 nightly", 90.0),
        ("a 2 night stay in Rome for 2 guests at $150 a night", 150.0),
    ],
)
def test_a_price_per_night_is_still_read(text, price):
    assert parse_rules(text).requirements.max_price_per_night == price


def _model_answering(body: dict) -> OllamaParser:
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={"response": json.dumps(body)}))
    return OllamaParser("http://ollama", "qwen-test", client=httpx.Client(base_url="http://ollama", transport=transport))


def test_the_model_cannot_fill_preferences_with_other_facts():
    """The real qwen3:8b did exactly this on 10 of 20 golden requests: amenities, the city, the guest count and the
    budget came back as "soft preferences", and each one is literally in the text, so a "is it in the text" check passed."""
    text = "Hot tub and wifi in Aspen for 4 people, walkable, up to $200 a night"
    llm = _model_answering(
        {
            "soft_preferences": ["hot tub", "wifi", "Aspen", "4 people", "up to $200 a night", "walkable", "cozy"],
        }
    )
    result = parse_request(text, llm)
    assert result.parser["method"] == "llm"
    assert result.requirements.soft_preferences == ["walkable"]  # only the fixed list, and only if the text says it
    assert sorted(result.requirements.required_amenities) == ["hot_tub", "wifi"]  # amenities stay where they belong


@pytest.mark.parametrize(
    ("text", "city"),
    [
        ("a house in Austin in July for 2 guests", "Austin"),
        ("two of us heading to Lisbon next month for 2 guests", "Lisbon"),
        ("in Rome this weekend for 2 guests", "Rome"),
        ("a flat in Paris over Christmas for 3 guests", "Paris"),
        ("in New York City tomorrow for 2 guests", "New York City"),
        ("stay in San Jose until Friday for 2 guests", "San Jose"),
        ("cabin in Lake Tahoe by the water for 4 guests", "Lake Tahoe"),
        ("apartment in Salt Lake City for 2 guests", "Salt Lake City"),
        ("a house in Santa Cruz for 2 guests", "Santa Cruz"),
    ],
)
def test_the_city_stops_at_a_time_or_place_word(text, city):
    """Before: 'Rome this weekend', 'Austin in July', 'New York City tomorrow' were taken as the city name."""
    assert parse_rules(text).requirements.city == city


def test_a_city_found_by_the_model_removes_the_rules_missing_city_warning():
    """The real model finds a city the rules miss (they need a word like 'in', or "City, 2 guests"). Before, the rules'
    'Please include a destination city.' stayed on screen next to the filled city."""
    text = "San Francisco trip, 2 guests, 4+ stars, pet-friendly"
    assert "Please include a destination city." in parse_rules(text).warnings
    result = parse_request(text, _model_answering({"city": "San Francisco"}))
    assert result.requirements.city == "San Francisco" and result.requirements.guests == 2
    assert result.warnings == []
    assert result.search_blocked is False


def test_a_city_the_model_invents_does_not_remove_the_warning():
    result = parse_request("a place for 2 guests", _model_answering({"city": "Paris"}))
    assert result.requirements.city is None
    assert "Please include a destination city." in result.warnings
