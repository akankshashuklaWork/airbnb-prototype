from typing import Annotated

from api_contract import StrictModel
from pydantic import Field

Identifier = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")]
Score = Annotated[int, Field(strict=True, ge=1, le=5)]


class CreateReview(StrictModel):
    reservation_id: Identifier
    rating: Score
    review_text: Annotated[str, Field(min_length=1, max_length=4000)]
    categories: dict[str, Score] | None = None


class ReviewId(StrictModel):
    review_id: Identifier


class Respond(ReviewId):
    response_text: Annotated[str, Field(min_length=1, max_length=2000)]


class ByProperty(StrictModel):
    property_id: Identifier
    min_rating: Score | None = None
    page: Annotated[int, Field(strict=True, ge=1, le=10000)] = 1
    page_size: Annotated[int, Field(strict=True, ge=1, le=50)] = 20
