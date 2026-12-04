from typing import Literal

from pydantic import BaseModel, Field

Topic = Literal["workload", "management", "pay", "growth", "culture", "tools", "other"]


class SubmitFeedback(BaseModel):
    topic: Topic
    rating: int = Field(ge=1, le=5, description="1 = very unhappy, 5 = very happy")
    comment: str | None = Field(default=None, max_length=500, description="Optional. Do not include names, ids or contact details.")


class Received(BaseModel):
    received: bool
    anonymous: bool
    note: str


class TopicSummary(BaseModel):
    topic: str
    responses: int
    average_rating: float
    low_ratings_pct: int
    average_sentiment: float | None = None
    common_words: list[tuple[str, int]] = []


class MonthSummary(BaseModel):
    month: str
    responses: int
    average_rating: float


class Summary(BaseModel):
    responses: int | None = None
    shown: bool
    reason: str | None = None  # why nothing is shown (a group under the minimum)
    average_rating: float | None = None
    topics: list[TopicSummary]
    topics_hidden_small_group: int | None = None
    by_month: list[MonthSummary] = []
    note: str | None = None
