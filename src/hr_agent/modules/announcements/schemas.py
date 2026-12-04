from datetime import datetime

from pydantic import BaseModel, Field


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=3, max_length=2000)
    audience: str = Field(default="all", max_length=20, description="'all' or a department code such as ENG")


class AnnouncementOut(BaseModel):
    id: int
    title: str
    body: str
    audience: str
    published_at: datetime | None


class Drafted(BaseModel):
    submitted: bool
    approval_id: int
    status: str
    approver: str
    audience: str


class DraftRow(BaseModel):
    id: int
    title: str
    body: str
    audience: str
    status: str  # pending | rejected
    created_at: datetime
    author: str
    approval_id: int | None
