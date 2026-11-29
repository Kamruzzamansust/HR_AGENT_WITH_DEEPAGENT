from typing import Literal

from pydantic import BaseModel, Field

Topic = Literal["workload", "management", "pay", "growth", "culture", "tools", "other"]


class SubmitFeedback(BaseModel):
    topic: Topic
    rating: int = Field(ge=1, le=5, description="1 = very unhappy, 5 = very happy")
    comment: str | None = Field(default=None, max_length=500, description="Optional. Do not include names, ids or contact details.")
