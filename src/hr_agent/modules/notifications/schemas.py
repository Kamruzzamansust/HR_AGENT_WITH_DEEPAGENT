from datetime import datetime

from pydantic import BaseModel, Field


class NotificationOut(BaseModel):
    id: int
    kind: str
    title: str
    body: str
    ref: str | None
    created_at: datetime
    read: bool


class MarkRead(BaseModel):
    ids: list[int] | None = Field(default=None, max_length=200, description="Notification ids; omit to mark all as read")


class ReadOut(BaseModel):
    marked: int
