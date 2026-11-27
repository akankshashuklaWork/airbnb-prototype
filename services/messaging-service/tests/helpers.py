from datetime import UTC, datetime, timedelta

import jwt


def auth(user="guest-one", role="guest"):
    return {
        "Authorization": "Bearer "
        + jwt.encode(
            {"sub": user, "role": role, "exp": datetime.now(UTC) + timedelta(minutes=5)},
            "test-secret-messaging-with-at-least-32-bytes",
            algorithm="HS256",
        )
    }


class Directory:
    def verify(self, caller, body, token, trace_id):
        return body.property_id


def open_thread(client, user="guest-one", property_id=None):
    result = client.post(
        "/threads/open", json={"participant_id": "host-one", "property_id": property_id}, headers=auth(user)
    )
    assert result.status_code in (200, 201), result.text
    return result.json()["data"]["thread_id"]


def send(client, thread, text="Hello", key="message-one", user="guest-one", role="guest"):
    return client.post(
        "/messages/send",
        json={"thread_id": thread, "message_text": text, "client_message_id": key},
        headers=auth(user, role),
    )
