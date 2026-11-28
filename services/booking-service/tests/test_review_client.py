import json

import httpx
import pytest
from api_contract import ApiError
from app.clients.review_client import HttpReviewReader


def test_all_pages_and_properties_are_checked_without_forwarding_private_auth():
    calls = []

    def reply(request):
        body = json.loads(request.content)
        calls.append(body)
        assert request.headers["X-Trace-Id"] == "trace-reviews"
        assert "Authorization" not in request.headers
        p, page = body["property_id"], body["page"]
        rows = [{"property_id": p, "reservation_id": f"{p}-{i}"} for i in range(50)] if page == 1 else [
            {"property_id": p, "reservation_id": f"{p}-reviewed"}
        ]
        return httpx.Response(200, json={"data": rows, "page": {"page": page, "page_size": 50, "total": 51}})

    client = httpx.Client(base_url="http://reviews", transport=httpx.MockTransport(reply))
    result = HttpReviewReader("http://reviews", client=client).reviewed_reservations({"p1", "p2"}, "trace-reviews")
    assert {"p1-reviewed", "p2-reviewed"} <= result
    assert len(result) == 102 and len(calls) == 4


@pytest.mark.parametrize("response", [
    httpx.Response(503),
    httpx.Response(200, json={"data": [], "page": {"page": 1, "page_size": 50, "total": 1}}),
    httpx.Response(200, json={"data": [{"property_id": "wrong", "reservation_id": "r"}],
                              "page": {"page": 1, "page_size": 50, "total": 1}}),
])
def test_unavailable_or_incomplete_answers_never_become_no_reviews(response):
    client = httpx.Client(base_url="http://reviews", transport=httpx.MockTransport(lambda _: response))
    with pytest.raises(ApiError) as error:
        HttpReviewReader("http://reviews", client=client).reviewed_reservations({"p"})
    assert error.value.status_code == 503


def test_deleted_property_without_any_reviews_has_no_reviewed_reservations():
    client = httpx.Client(base_url="http://reviews", transport=httpx.MockTransport(lambda _: httpx.Response(404)))
    assert HttpReviewReader("http://reviews", client=client).reviewed_reservations({"deleted"}) == set()


def test_no_eligible_properties_does_not_contact_review_service():
    def unexpected(_):
        raise AssertionError("No lookup needed")

    client = httpx.Client(base_url="http://reviews", transport=httpx.MockTransport(unexpected))
    assert HttpReviewReader("http://reviews", client=client).reviewed_reservations(set()) == set()


def test_timeout_surfaces_retryable_dependency_error():
    def timeout(_):
        raise httpx.ReadTimeout("late")

    client = httpx.Client(base_url="http://reviews", transport=httpx.MockTransport(timeout))
    with pytest.raises(ApiError) as error:
        HttpReviewReader("http://reviews", client=client).reviewed_reservations({"p"})
    assert error.value.status_code == 503
