from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx
import pytest
from app.agents.parser import HttpPropertySearch, MongoPoolStore, ParserAgent
from app.agents.requirements import OllamaParser, ParserUnavailable, Requirements, parse_request
from app.harness.guard import ActionGuard
from app.harness.runner import Context
from event_contracts import make_envelope, validate_envelope
from platform_kit import PermanentError, TransientError

GOLDEN = [
    ("Find an apartment in San Jose for 2 guests", "San Jose", 2),
    ("Need a house near Seattle for two people", "Seattle", 2),
    ("Book a condo around Austin for a party of 3", "Austin", 3),
    ("Need a stay to visit Rome for 2 guests", "Rome", 2),
    ("Find a place in New York for 2 adults and 1 child", "New York", 3),
    ("Find somewhere in Paris for 1 person", "Paris", 1),
    ("I'd like a cabin around Denver for 4 people", "Denver", 4),
    ("Get me a villa near Lisbon for a group of 2", "Lisbon", 2),
    ("Looking for a room in Tokyo for three guests", "Tokyo", 3),
    ("Need a rental in Toronto for 4 people", "Toronto", 4),
    ("Book a place in London for 2 guests", "London", 2),
    ("We want an Airbnb near Vancouver for 5 guests", "Vancouver", 5),
    ("I need a place to stay in Dublin with space for 2 guests", "Dublin", 2),
    ("Find a home in Phoenix, party of 4", "Phoenix", 4),
    ("Get an apartment in Boston for 2 adults and 2 kids", "Boston", 4),
    ("San Jose for 2 people with parking", "San Jose", 2),
    ("San Jose, 4 friends, under 150 a night", "San Jose", 4),
    ("Need a house in San Francisco Dec 28, 2027 to Dec 30, 2027 for 2", "San Francisco", 2),
    ("A couple looking for a place in San Jose with a kitchen", "San Jose", 2),
    ("A couple of days in San Jose for 3 travelers", "San Jose", 3),
    ("Somewhere in Austin, solo trip", "Austin", 1),
    ("Find a place in Chicago for a group of 5", "Chicago", 5),
    ("Need a stay to visit Miami for 3 guests", "Miami", 3),
    ("Find a condo in Los Angeles for 2 people", "Los Angeles", 2),
    ("Find an apartment near Portland, for two", "Portland", 2),
    ("Reserve a place in San Francisco for 1 guest", "San Francisco", 1),
]


class FakeSearch:
    def __init__(self, properties=None):
        self.properties = properties or []
        self.calls = []

    def search(self, requirements):
        self.calls.append(requirements)
        return self.properties


class FakePoolStore:
    def __init__(self):
        self.pools = []

    def save(self, pool):
        existing = next((item for item in self.pools if item["pool_id"] == pool["pool_id"]), None)
        if existing is not None:
            return existing
        self.pools.append(pool)
        return pool


def context():
    return Context({}, set(), ActionGuard("parser"))


def parse_values(text, llm=None):
    result = parse_request(text, llm)
    return result.requirements, result.warnings, result.parser


@pytest.mark.parametrize(("text", "city", "guests"), GOLDEN)
def test_rules_parse_golden_city_and_guest_requests(text, city, guests):
    requirements, warnings, _ = parse_values(text)
    assert requirements.city == city
    assert requirements.guests == guests
    assert warnings == []


def test_rules_parse_dates_nights_price_rating_amenities_and_preferences():
    text = (
        "Find an apartment in San Jose for two guests from 2099-05-10 to 2099-05-13, "
        "under $250/night, rating 4.5+, with parking and a kitchen, quiet and walkable"
    )
    requirements, warnings, _ = parse_values(text)
    assert requirements.model_dump(mode="json") == {
        "city": "San Jose",
        "check_in": "2099-05-10",
        "check_out": "2099-05-13",
        "nights": 3,
        "guests": 2,
        "max_price_per_night": 250.0,
        "min_rating": 4.5,
        "required_amenities": ["kitchen", "parking"],
        "property_types": ["APARTMENT"],
        "soft_preferences": ["quiet", "walkable"],
    }
    assert warnings == []


def test_invalid_or_missing_guest_and_city_are_reported_without_defaults():
    requirements, warnings, _ = parse_values("Find a quiet place with a kitchen")
    assert requirements.city is None and requirements.guests is None
    assert warnings == ["Please include a destination city.", "Please include the number of guests."]
    requirements, warnings, _ = parse_values("Find a place in San Jose for 20 guests")
    assert requirements.city == "San Jose" and requirements.guests is None
    assert "Guest count must be between 1 and 16." in warnings
    requirements, warnings, _ = parse_values("Find a place in Rome for two guests")
    assert requirements.city == "Rome" and requirements.guests == 2
    assert warnings == []
    requirements, warnings, _ = parse_values("Find a place in Rome")
    assert requirements.city == "Rome" and requirements.guests is None
    assert warnings == ["Please include the number of guests."]
    requirements, warnings, _ = parse_values("Find an apartment for two guests")
    assert requirements.city is None and requirements.guests == 2
    assert warnings == ["Please include a destination city."]


@pytest.mark.parametrize(
    ("text", "city", "guests"),
    [
        ("Need a stay to visit Rome for 2 guests", "Rome", 2),
        ("Find a place in New York for 2 adults and 1 child", "New York", 3),
        ("Find somewhere in Seattle for a party of 2 with parking", "Seattle", 2),
        ("We are 4 people looking near San Jose", "San Jose", 4),
        ("Book a place around Toronto for two guests", "Toronto", 2),
    ],
)
def test_city_and_guest_variations_are_not_misparsed(text, city, guests):
    requirements, warnings, _ = parse_values(text)
    assert requirements.city == city
    assert requirements.guests == guests
    assert warnings == []


def test_month_name_dates_are_parsed_and_year_rollover_is_preserved():
    requirements, warnings, _ = parse_values(
        "Find a place in Rome for two guests from May 10 to May 12, 2099"
    )
    assert requirements.check_in.isoformat() == "2099-05-10"
    assert requirements.check_out.isoformat() == "2099-05-12"
    assert requirements.nights == 2
    assert warnings == []

    requirements, warnings, _ = parse_values(
        "Find a place in Rome for two guests from December 30, 2099 to January 2, 2100"
    )
    assert requirements.check_in.isoformat() == "2099-12-30"
    assert requirements.check_out.isoformat() == "2100-01-02"
    assert warnings == []


def test_unsupported_or_yearless_requested_dates_block_search():
    for text, expected_warning in [
        (
            "Find a place in Rome for 2 guests, check in next weekend",
            "Please provide check-in and check-out dates in a supported explicit format.",
        ),
    ]:
        result = parse_request(text)
        assert result.search_blocked is True
        assert expected_warning in result.warnings


def test_negated_amenities_are_not_reported_as_requirements():
    requirements, _, _ = parse_values("Find a place in Rome for 2 guests without parking")
    assert requirements.required_amenities == []


def test_explicit_dates_that_are_invalid_or_in_the_past_are_not_used():
    result = parse_request("Find a place in Rome for 2 guests from 2020-01-01 to 2020-01-03")
    requirements, warnings = result.requirements, result.warnings
    assert requirements.check_in is None and requirements.check_out is None
    assert "The requested check-in date is in the past." in warnings
    assert result.search_blocked is True


def test_llm_failure_uses_rules_and_reports_fallback():
    class FailedLLM:
        model = "qwen-test"

        def parse(self, _):
            raise ParserUnavailable("timeout")

    requirements, warnings, parser = parse_values("Find a place in Rome for 2 guests", FailedLLM())
    assert (requirements.city, requirements.guests) == ("Rome", 2)
    assert parser == {"method": "rules", "model": "deterministic-rules", "version": "1"}
    assert warnings == ["AI parsing was unavailable; deterministic rules were used."]


def test_ollama_response_is_validated_and_merged_only_with_grounded_facts():
    response_body = {
        "city": "San Jose",
        "check_in": "2099-05-10",
        "check_out": "2099-05-12",
        "nights": 2,
        "guests": 2,
        "max_price_per_night": 250,
        "min_rating": 4.5,
        "required_amenities": ["parking"],
        "property_types": ["HOUSE"],
        "soft_preferences": ["quiet"],
    }
    client = httpx.Client(
        base_url="http://ollama",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"response": json.dumps(response_body)})),
    )
    requirements, warnings, parser = parse_values(
        "Find a quiet house in San Jose for 2 guests from 2099-05-10 to 2099-05-12, under $250/night, "
        "rating 4.5+, with parking",
        OllamaParser("http://ollama", "qwen-test", client=client),
    )
    assert requirements.city == "San Jose" and requirements.guests == 2
    assert requirements.property_types == ["HOUSE"]
    assert parser == {"method": "llm", "model": "qwen-test", "version": "1"}
    assert warnings == []


def test_ollama_dates_are_used_only_for_explicit_grounded_date_pairs():
    response_body = {
        "city": "Rome",
        "check_in": "2099-06-10",
        "check_out": "2099-06-12",
        "nights": 2,
        "guests": 2,
        "max_price_per_night": None,
        "min_rating": None,
        "required_amenities": [],
        "property_types": [],
        "soft_preferences": [],
    }
    client = httpx.Client(
        base_url="http://ollama",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"response": json.dumps(response_body)})),
    )
    text = "Find a place in Rome for two guests, check in June 10, 2099 and check out June 12, 2099"
    result = parse_request(text, OllamaParser("http://ollama", "qwen-test", client=client))
    assert result.requirements.check_in.isoformat() == "2099-06-10"
    assert result.requirements.check_out.isoformat() == "2099-06-12"
    assert result.search_blocked is False
    assert result.warnings == []

    result = parse_request(
        "Find a place in Rome for two guests, check in next weekend",
        OllamaParser("http://ollama", "qwen-test", client=client),
    )
    assert result.requirements.check_in is None and result.requirements.check_out is None
    assert result.search_blocked is True

    mismatched_body = response_body | {"check_in": "2099-06-11", "check_out": "2099-06-13"}
    mismatched_client = httpx.Client(
        base_url="http://ollama",
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json={"response": json.dumps(mismatched_body)})
        ),
    )
    result = parse_request(
        "Find a place in Rome for two guests, check in June 10, 2099 and check out June 12, 2099",
        OllamaParser("http://ollama", "qwen-test", client=mismatched_client),
    )
    assert result.requirements.check_in is None and result.requirements.check_out is None
    assert result.search_blocked is True


def test_ollama_numeric_preferences_are_used_only_when_the_text_supports_them():
    response_body = {
        "city": "Rome",
        "check_in": None,
        "check_out": None,
        "nights": None,
        "guests": 2,
        "max_price_per_night": 250,
        "min_rating": 4.5,
        "required_amenities": [],
        "property_types": [],
        "soft_preferences": [],
    }
    client = httpx.Client(
        base_url="http://ollama",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"response": json.dumps(response_body)})),
    )
    result = parse_request(
        "Find a place in Rome for 2 guests, nightly limit $250 and 4.5-star minimum",
        OllamaParser("http://ollama", "qwen-test", client=client),
    )
    assert result.requirements.max_price_per_night == 250
    assert result.requirements.min_rating == 4.5

    mismatched_body = response_body | {"max_price_per_night": 4.5, "min_rating": 250}
    mismatched_client = httpx.Client(
        base_url="http://ollama",
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json={"response": json.dumps(mismatched_body)})
        ),
    )
    result = parse_request(
        "Find a place in Rome for 2 guests, nightly limit $250 and 4.5-star minimum",
        OllamaParser("http://ollama", "qwen-test", client=mismatched_client),
    )
    assert result.requirements.max_price_per_night is None
    assert result.requirements.min_rating is None


def test_ollama_http_failure_automatically_uses_rules():
    client = httpx.Client(
        base_url="http://ollama",
        transport=httpx.MockTransport(lambda _: httpx.Response(500)),
    )
    requirements, warnings, parser = parse_values(
        "Find a place in Rome for 2 guests",
        OllamaParser("http://ollama", "qwen-test", client=client),
    )
    assert (requirements.city, requirements.guests) == ("Rome", 2)
    assert parser["method"] == "rules"
    assert warnings == ["AI parsing was unavailable; deterministic rules were used."]


def test_ollama_timeout_automatically_uses_rules():
    def timeout(_):
        raise httpx.ReadTimeout("Ollama timed out")

    client = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(timeout))
    requirements, warnings, parser = parse_values(
        "Find a place in Rome for 2 guests",
        OllamaParser("http://ollama", "qwen-test", client=client),
    )
    assert (requirements.city, requirements.guests) == ("Rome", 2)
    assert parser["method"] == "rules"
    assert warnings == ["AI parsing was unavailable; deterministic rules were used."]


def test_llm_cannot_override_missing_or_conflicting_core_facts():
    class FakeLLM:
        model = "qwen-test"

        def parse(self, _):
            return Requirements(city="Lisbon", guests=16, required_amenities=["parking"], soft_preferences=["quiet"])

    requirements, warnings, parser = parse_values(
        "Find a quiet house in San Jose for 2 guests with parking", FakeLLM()
    )
    assert (requirements.city, requirements.guests) == ("San Jose", 2)
    assert requirements.required_amenities == ["parking"] and requirements.soft_preferences == ["quiet"]
    assert parser["method"] == "llm" and warnings == []


def test_missing_required_facts_skip_property_search_and_persist_warnings():
    search, store = FakeSearch(), FakePoolStore()
    agent = ParserAgent(search, store, clock=lambda: datetime(2026, 1, 1, tzinfo=UTC))
    result = agent.handle(
        {"trace_id": "trace-12345678", "payload": {"task_id": "task-1", "request_text": "Find a quiet place"}},
        context(),
    )
    assert search.calls == []
    assert store.pools[0]["properties"] == []
    assert result[0].payload["pool_size"] == 0
    assert result[0].payload["warnings"] == [
        "Please include a destination city.",
        "Please include the number of guests.",
    ]


def test_invalid_requested_dates_skip_property_search_instead_of_searching_without_dates():
    search, store = FakeSearch([{"property_id": "property-1"}]), FakePoolStore()
    agent = ParserAgent(search, store)
    result = agent.handle(
        {
            "trace_id": "trace-12345678",
            "payload": {
                "task_id": "task-1",
                "request_text": "Find a place in Rome for 2 guests from 2020-01-01 to 2020-01-03",
            },
        },
        context(),
    )
    assert search.calls == []
    assert store.pools[0]["properties"] == []
    assert result[0].payload["pool_size"] == 0
    assert "The requested check-in date is in the past." in result[0].payload["warnings"]
    assert not any("No active properties matched" in warning for warning in result[0].payload["warnings"])


def test_parser_output_passes_the_shared_kafka_event_contract():
    agent = ParserAgent(FakeSearch(), FakePoolStore())
    [output] = agent.handle(
        {
            "trace_id": "trace-12345678",
            "payload": {"task_id": "task-1", "request_text": "Find a place in Rome for 2 guests"},
        },
        context(),
    )
    envelope = make_envelope(
        output.event_type,
        "ai_task",
        "task-1",
        {"task_id": "task-1", **output.payload},
        actor_id="agent-parser",
        idempotency_key="ai.requests.parsed-task-1",
        trace_id="trace-12345678",
    )
    assert validate_envelope(envelope, "ai.requests") == envelope


def test_parser_caps_candidate_pool_at_forty():
    properties = [{"property_id": f"property-{i}"} for i in range(45)]
    search, store = FakeSearch(properties), FakePoolStore()
    agent = ParserAgent(search, store)
    result = agent.handle(
        {"trace_id": "trace-12345678", "payload": {"task_id": "task-1", "request_text": "Stay in Rome for 2 guests"}},
        context(),
    )
    assert len(store.pools[0]["properties"]) == 40
    assert result[0].payload["pool_size"] == 40


def test_parser_redelivery_keeps_the_first_saved_pool():
    search, store = FakeSearch([{"property_id": "property-first"}]), FakePoolStore()
    agent = ParserAgent(search, store)
    envelope = {
        "trace_id": "trace-12345678",
        "payload": {"task_id": "task-1", "request_text": "Stay in Rome for 2 guests"},
    }
    first = agent.handle(envelope, context())[0]
    search.properties = [{"property_id": "property-second"}]
    second = agent.handle(envelope, context())[0]
    assert store.pools[0]["properties"] == [{"property_id": "property-first"}]
    assert first.payload == second.payload


def test_mongo_pool_store_does_not_replace_an_existing_snapshot():
    from pymongo.errors import DuplicateKeyError

    class Collection:
        rows = {}

        def insert_one(self, pool):
            if pool["pool_id"] in self.rows:
                raise DuplicateKeyError("duplicate pool")
            self.rows[pool["pool_id"]] = dict(pool)

        def find_one(self, query, _projection):
            return self.rows.get(query["pool_id"])

    class Database:
        def __init__(self):
            self.collection = Collection()

        def __getitem__(self, _):
            return self.collection

    database = Database()
    database.collection.rows = {}
    store = MongoPoolStore(database)
    original = {"pool_id": "pool-task-1", "task_id": "task-1", "trace_id": "trace-12345678", "properties": ["first"]}
    replacement = original | {"properties": ["second"]}
    assert store.save(original) == original
    assert store.save(replacement) == original


def test_property_search_requests_hard_constraints_and_caps_results():
    captured = {}

    def respond(request):
        captured.update(json.loads(request.content))
        properties = [{"property_id": f"property-{i}"} for i in range(45)]
        return httpx.Response(200, json={"data": properties})

    client = httpx.Client(base_url="http://property", transport=httpx.MockTransport(respond))
    search = HttpPropertySearch("http://property", client=client)
    requirements = Requirements(city="Rome", guests=2)
    properties = search.search(requirements)
    assert captured == {
        "city": "Rome", "check_in": None, "check_out": None, "guests": 2,
        "page": 1, "page_size": 40, "sort": "rating_desc",
    }
    assert len(properties) == 40


def test_property_search_sends_the_guests_budget_amenities_and_minimum_rating():
    captured = {}

    def respond(request):
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"data": [{"property_id": "property-1"}]})

    client = httpx.Client(base_url="http://property", transport=httpx.MockTransport(respond))
    requirements = Requirements(
        city="San Jose", guests=2, max_price_per_night=250, min_rating=4.5, required_amenities=["parking", "kitchen"],
    )
    HttpPropertySearch("http://property", client=client).search(requirements)
    assert captured["max_price"] == 250
    assert captured["amenities"] == ["parking", "kitchen"]
    assert captured["min_rating"] == 4.5


def test_no_match_warning_names_the_limits_the_guest_set():
    store = FakePoolStore()
    agent = ParserAgent(FakeSearch([]), store)
    result = agent.handle(
        {"trace_id": "trace-12345678", "payload": {
            "task_id": "task-1", "request_text": "Stay in Rome for 2 guests under $50 per night with wifi and parking"}},
        context(),
    )
    warning = result[0].payload["warnings"][0]
    assert "budget of $50 per night" in warning
    assert "wifi, parking" in warning
    assert result[0].payload["pool_size"] == 0


def test_no_match_warning_without_limits_stays_about_location_dates_and_guests():
    store = FakePoolStore()
    agent = ParserAgent(FakeSearch([]), store)
    result = agent.handle(
        {"trace_id": "trace-12345678", "payload": {"task_id": "task-1", "request_text": "Stay in Rome for 2 guests"}},
        context(),
    )
    warning = result[0].payload["warnings"][0]
    assert warning.endswith("guest-count requirements.")
    assert "budget" not in warning


def test_property_search_leaves_out_constraints_the_guest_did_not_state():
    captured = {}

    def respond(request):
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"data": []})

    client = httpx.Client(base_url="http://property", transport=httpx.MockTransport(respond))
    HttpPropertySearch("http://property", client=client).search(Requirements(city="Rome", guests=2))
    assert not {"max_price", "amenities", "min_rating"} & captured.keys()


def test_property_service_outage_is_retryable():
    client = httpx.Client(
        base_url="http://property",
        transport=httpx.MockTransport(lambda _: httpx.Response(503)),
    )
    with pytest.raises(TransientError):
        HttpPropertySearch("http://property", client=client).search(Requirements(city="Rome", guests=2))


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(400, text="invalid request"),
        httpx.Response(200, json={"data": {"property_id": "property-1"}}),
        httpx.Response(200, json={"data": [{"id": "property-1"}]}),
    ],
)
def test_property_service_refusal_or_invalid_response_is_permanent(response):
    client = httpx.Client(
        base_url="http://property",
        transport=httpx.MockTransport(lambda _: response),
    )
    with pytest.raises(PermanentError):
        HttpPropertySearch("http://property", client=client).search(Requirements(city="Rome", guests=2))


def test_ollama_request_turns_model_thinking_off():
    """qwen3 thinks before answering unless told not to; the parser uses only the JSON, so thinking is pure latency."""
    sent = {}

    def answer(request):
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"response": json.dumps({"city": None})})

    client = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(answer))
    OllamaParser("http://ollama", "qwen-test", client=client).parse("A room in Austin for 2")
    assert sent["think"] is False and sent["stream"] is False
