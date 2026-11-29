from datetime import UTC, datetime, timedelta

import jwt
from api_contract import ApiError, ErrorCode


def auth(user="guest-one", role="guest", *, expired=False):
    return {
        "Authorization": "Bearer "
        + jwt.encode(
            {"sub": user, "role": role, "exp": datetime.now(UTC) + timedelta(minutes=-5 if expired else 5)},
            "test-secret-reviews-with-at-least-32-bytes",
            algorithm="HS256",
        )
    }


class Directory:
    def __init__(self):
        self.stay = {
            "reservation_id": "reservation-one",
            "property_id": "property-one",
            "guest_id": "guest-one",
            "host_id": "host-one",
            "check_out": datetime.now(UTC).date(),
            "status": "CONFIRMED",
        }
        self.host_id = "host-one"
        self.missing_property = False
        self.calls = []

    def reservation(self, reservation_id, token, trace_id):
        self.calls.append((reservation_id, token, trace_id))
        return self.stay | {"reservation_id": reservation_id}

    def property(self, property_id, token, trace_id):
        self.calls.append((property_id, token, trace_id))
        if self.missing_property:
            raise ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "Property not found")
        return {"property_id": property_id, "host_id": self.host_id}


def create(client, reservation="reservation-one", **patch):
    return client.post(
        "/reviews/create",
        json={"reservation_id": reservation, "rating": 4, "review_text": "A pleasant stay", **patch},
        headers=auth(),
    )


def respond(client, review_id, user="host-one", **patch):
    return client.post(
        "/reviews/respond",
        json={"review_id": review_id, "response_text": "Thank you", **patch},
        headers=auth(user, "host"),
    )
