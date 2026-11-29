from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from api_contract.conformance import compare_routes, load_endpoints
from event_contracts import validate_envelope
from helpers import auth, create, respond


def test_completed_stay_creates_public_review_and_pending_event(api):
    client, store, directory = api
    result = create(client, review_text="  Comfortable room  ", categories={"cleanliness": 5})
    assert result.status_code == 201, result.text
    review = result.json()["data"]
    assert review["review_text"] == "Comfortable room"
    assert review["guest_id"] == "guest-one" and review["host_id"] == "host-one"
    assert review["categories"] == {"cleanliness": 5}
    assert directory.calls[0][1].startswith("Bearer ")
    assert directory.calls[0][2] == result.headers["X-Trace-Id"]
    saved = store.reviews.find_one({})
    event = saved["outbox"]["created"]["event"]
    validate_envelope(event, "review.created")
    assert event["payload"]["review_id"] == review["review_id"]
    assert saved["outbox"]["created"]["published"] is False
    fetched = client.post("/reviews/get", json={"review_id": review["review_id"]})
    assert fetched.json()["data"] == review
    assert not {"outbox", "event", "_id", "flags"} & review.keys()


@pytest.mark.parametrize("status,days", [("PENDING", 0), ("CANCELLED", -1), ("CONFIRMED", 1)])
def test_ineligible_stay_does_not_write_review_or_event(api, status, days):
    client, store, directory = api
    directory.stay.update(status=status, check_out=datetime.now(UTC).date() + timedelta(days=days))
    result = create(client)
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "STAY_NOT_COMPLETED"
    assert store.reviews.count_documents({}) == 0


def test_other_guest_cannot_review(api):
    client, store, directory = api
    directory.stay["guest_id"] = "guest-other"
    result = create(client)
    assert result.status_code == 403
    assert result.json()["error"]["code"] == "NOT_OWNER"
    assert store.reviews.count_documents({}) == 0


def test_ten_concurrent_creates_have_one_document_and_creation_event(api):
    client, store, _ = api
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lambda _: create(client), range(10)))
    assert sorted(result.status_code for result in results) == [201] + [409] * 9
    assert {result.json()["error"]["code"] for result in results if result.status_code == 409} == {"ALREADY_REVIEWED"}
    assert store.reviews.count_documents({}) == 1
    assert list(store.reviews.find_one({})["outbox"]) == ["created"]


def test_ten_concurrent_responses_preserve_creation_event_and_one_response(api):
    client, store, _ = api
    review_id = create(client).json()["data"]["review_id"]
    creation = store.reviews.find_one({})["outbox"]["created"]
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lambda index: respond(client, review_id, response_text=f"Reply {index}"), range(10)))
    assert sorted(result.status_code for result in results) == [200] + [409] * 9
    assert {result.json()["error"]["code"] for result in results if result.status_code == 409} == {"ALREADY_RESPONDED"}
    saved = store.reviews.find_one({})
    assert saved["outbox"]["created"] == creation
    validate_envelope(saved["outbox"]["responded"]["event"], "review.responded")
    winner = next(result.json()["data"] for result in results if result.status_code == 200)
    assert saved["response_text"] == winner["response_text"]


def test_reply_checks_authoritative_current_property_owner(api):
    client, store, directory = api
    review_id = create(client).json()["data"]["review_id"]
    assert respond(client, review_id, "host-other").status_code == 403
    directory.host_id = "host-new"
    assert respond(client, review_id).status_code == 403
    assert "responded" not in store.reviews.find_one({})["outbox"]
    assert respond(client, review_id, "host-new").status_code == 200
    assert store.reviews.find_one({})["outbox"]["responded"]["event"]["payload"]["host_id"] == "host-new"


def test_only_the_four_contracted_routes_are_exposed(api):
    assert compare_routes(api[0].app, load_endpoints("review-service")) == ([], [])
    assert api[0].get("/health").status_code == api[0].get("/ready").status_code == 200


def test_paging_filters_and_exact_all_review_summary(api):
    client, store, directory = api
    for index in range(23):
        assert create(client, f"reservation-{index}", rating=index % 5 + 1).status_code == 201
    # Equal timestamps must still have a stable secondary order across page boundaries.
    store.reviews.update_many({}, {"$set": {"created_datetime": datetime(2026, 1, 1, tzinfo=UTC)}})
    directory.calls.clear()
    first = client.post("/reviews/byProperty", json={"property_id": "property-one"}).json()
    second = client.post("/reviews/byProperty", json={"property_id": "property-one", "page": 2}).json()
    assert first["page"] == {"page": 1, "page_size": 20, "total": 23}
    assert len(first["data"]) == 20 and len(second["data"]) == 3
    assert len({row["review_id"] for row in first["data"] + second["data"]}) == 23
    assert first["summary"] == {"count": 23, "average": pytest.approx(sum(index % 5 + 1 for index in range(23)) / 23)}
    filtered = client.post(
        "/reviews/byProperty",
        json={"property_id": "property-one", "min_rating": 5, "page_size": 1},
    ).json()
    assert filtered["page"] == {"page": 1, "page_size": 1, "total": 4}
    assert filtered["summary"] == first["summary"]
    assert filtered["data"][0]["rating"] == 5
    assert not {"outbox", "_id", "flags"} & filtered["data"][0].keys()
    assert directory.calls == []


def test_two_thousand_reviews_keep_exact_average_without_rounding_drift(api):
    client, store, directory = api
    now = datetime.now(UTC)
    store.reviews.insert_many(
        [
            {
                "review_id": f"review-{index}",
                "reservation_id": f"reservation-{index}",
                "property_id": "property-one",
                "guest_id": "guest-one",
                "host_id": "host-one",
                "rating": 1 if index < 1000 else 5,
                "review_text": "Completed stay",
                "created_datetime": now,
            }
            for index in range(2000)
        ]
    )
    result = client.post("/reviews/byProperty", json={"property_id": "property-one", "page_size": 1})
    assert result.status_code == 200
    assert result.json()["summary"] == {"count": 2000, "average": 3}
    assert len(result.json()["data"]) == 1 and result.json()["page"]["total"] == 2000
    assert directory.calls == []


def test_checkout_boundary_uses_utc_day(api, monkeypatch):
    import app.main as main

    client, _, directory = api

    class Clock:
        @staticmethod
        def now(timezone):
            assert timezone is UTC
            # This is still the previous day in California.
            return datetime(2026, 11, 27, 0, 30, tzinfo=UTC)

    monkeypatch.setattr(main, "datetime", Clock)
    directory.stay["check_out"] = datetime(2026, 11, 27, tzinfo=UTC).date()
    assert create(client).status_code == 201


def test_deleted_property_reviews_remain_public_even_when_filtered_page_is_empty(api):
    client, _, directory = api
    review_id = create(client, rating=1).json()["data"]["review_id"]
    directory.missing_property = True
    directory.calls.clear()
    assert client.post("/reviews/get", json={"review_id": review_id}).status_code == 200
    result = client.post("/reviews/byProperty", json={"property_id": "property-one", "min_rating": 5, "page": 2})
    assert result.status_code == 200
    assert result.json()["data"] == []
    assert result.json()["summary"] == {"count": 1, "average": 1}
    assert directory.calls == []


def test_empty_existing_property_and_unknown_property_or_review(api):
    client, _, directory = api
    result = client.post("/reviews/byProperty", json={"property_id": "property-one"})
    assert result.status_code == 200
    assert result.json()["summary"] == {"count": 0, "average": 0}
    assert result.json()["data"] == [] and result.json()["page"]["total"] == 0
    directory.missing_property = True
    result = client.post("/reviews/byProperty", json={"property_id": "property-missing"})
    assert result.status_code == 404 and result.json()["error"]["code"] == "PROPERTY_NOT_FOUND"
    for route in ("/reviews/get", "/reviews/respond"):
        body = {"review_id": "review-missing"}
        if route.endswith("respond"):
            body["response_text"] = "Hello"
        result = client.post(route, json=body, headers=auth("host-one", "host"))
        assert result.status_code == 404 and result.json()["error"]["code"] == "REVIEW_NOT_FOUND"


@pytest.mark.parametrize(
    "patch",
    [
        {"rating": True},
        {"rating": 0},
        {"rating": 6},
        {"rating": 3.0},
        {"rating": "4"},
        {"categories": {"cleanliness": False}},
        {"categories": {"cleanliness": 1.5}},
        {"categories": {"cleanliness": 0}},
        {"categories": {"cleanliness": 6}},
        {"review_text": "  "},
        {"review_text": "x" * 4001},
        {"guest_id": "guest-other"},
        {"property_id": "property-other"},
        {"host_id": "host-other"},
    ],
)
def test_invalid_review_body_never_reaches_dependencies_or_persistence(api, patch):
    client, store, directory = api
    result = create(client, **patch)
    assert result.status_code == 422 and result.json()["error"]["code"] == "VALIDATION_ERROR"
    assert store.reviews.count_documents({}) == 0
    assert directory.calls == []


@pytest.mark.parametrize("patch", [{"response_text": " "}, {"response_text": "x" * 2001}, {"host_id": "host-other"}])
def test_invalid_response_keeps_creation_and_no_response_event(api, patch):
    client, store, _ = api
    review_id = create(client).json()["data"]["review_id"]
    assert respond(client, review_id, **patch).status_code == 422
    saved = store.reviews.find_one({})
    assert saved["response_text"] is None and list(saved["outbox"]) == ["created"]


def test_boundary_text_lengths_and_trimmed_response(api):
    client, _, _ = api
    review = create(client, review_text="x" * 4000, categories={"value": 1, "cleanliness": 5}).json()["data"]
    result = respond(client, review["review_id"], response_text="  " + "y" * 2000 + " \n")
    assert result.status_code == 200 and result.json()["data"]["response_text"] == "y" * 2000


@pytest.mark.parametrize(
    "patch",
    [
        {"min_rating": True},
        {"min_rating": 0},
        {"min_rating": 6},
        {"page": 0},
        {"page_size": 0},
        {"page_size": 51},
        {"page_size": True},
        {"guest_id": "guest-one"},
    ],
)
def test_property_pagination_validation(api, patch):
    result = api[0].post("/reviews/byProperty", json={"property_id": "property-one", **patch})
    assert result.status_code == 422


@pytest.mark.parametrize(
    "headers,status,code",
    [
        ({}, 401, "UNAUTHENTICATED"),
        ({"Authorization": "Bearer broken"}, 401, "UNAUTHENTICATED"),
        (auth(expired=True), 401, "TOKEN_EXPIRED"),
        (auth("host-one", "host"), 403, "FORBIDDEN"),
        (auth("service-one", "service"), 403, "FORBIDDEN"),
        (auth("host-one", "guest"), 403, "FORBIDDEN"),
    ],
)
def test_create_authentication_and_role_guard(api, headers, status, code):
    client, store, directory = api
    result = client.post(
        "/reviews/create",
        json={"reservation_id": "reservation-one", "rating": 5, "review_text": "Good"},
        headers=headers,
    )
    assert result.status_code == status and result.json()["error"]["code"] == code
    assert result.headers["X-Trace-Id"] == result.json()["error"]["trace_id"]
    assert store.reviews.count_documents({}) == 0 and directory.calls == []


def test_guest_cannot_respond_and_public_reads_need_no_valid_token(api):
    client, store, _ = api
    review_id = create(client).json()["data"]["review_id"]
    result = client.post("/reviews/respond", json={"review_id": review_id, "response_text": "Hi"}, headers=auth())
    assert result.status_code == 403
    assert store.reviews.find_one({})["response_text"] is None
    headers = {"Authorization": "Bearer broken"}
    assert client.post("/reviews/get", json={"review_id": review_id}, headers=headers).status_code == 200
    assert client.post("/reviews/byProperty", json={"property_id": "property-one"}, headers=headers).status_code == 200


def test_database_validator_rejects_noninteger_ratings(api):
    from pymongo.errors import WriteError

    client, store, _ = api
    create(client)
    document = store.reviews.find_one({})
    document.pop("_id")
    document.update(review_id="review-invalid", reservation_id="reservation-invalid", rating=True)
    with pytest.raises(WriteError, match="validation"):
        store.reviews.insert_one(document)
    assert store.reviews.count_documents({}) == 1


def test_database_outage_is_safe_and_readiness_is_unhealthy(api, monkeypatch):
    from pymongo.errors import AutoReconnect

    client, store, _ = api

    def unavailable(*args, **kwargs):
        raise AutoReconnect("private database diagnostics")

    monkeypatch.setattr(store.reviews, "find_one", unavailable)
    monkeypatch.setattr(store.database, "command", unavailable)
    result = client.post("/reviews/get", json={"review_id": "review-one"})
    assert result.status_code == 503 and result.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "private" not in result.text
    assert client.get("/ready").status_code == 503
