from typing import Annotated

from api_contract import StrictModel
from pydantic import AwareDatetime, Field

Identifier = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")]


class OpenThread(StrictModel):
    participant_id: Identifier
    property_id: Identifier | None = None
    reservation_id: Identifier | None = None


class ThreadId(StrictModel):
    thread_id: Identifier


class SendMessage(ThreadId):
    message_text: Annotated[str, Field(min_length=1, max_length=4000)]
    client_message_id: Identifier | None = None


class ListMessages(ThreadId):
    before: AwareDatetime | None = None
    limit: Annotated[int, Field(ge=1, le=50)] = 50


class ByUser(StrictModel):
    user_id: Identifier
    page: Annotated[int, Field(ge=1, le=10000)] = 1
