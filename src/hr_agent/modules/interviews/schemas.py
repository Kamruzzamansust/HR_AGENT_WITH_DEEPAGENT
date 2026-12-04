from typing import Literal

from pydantic import BaseModel, Field


class CodeIn(BaseModel):
    code: str = Field(min_length=10, max_length=80)


class JoinIn(CodeIn):
    consent: bool  # the candidate has read the notice and agrees; nothing starts without it
    language: Literal["en", "bn"] = "en"  # checked again against what this interview offers


class InfoOut(BaseModel):
    state: str  # early | open | closed | done
    vacancy_title: str
    scheduled_at: str
    opens_at: str
    minutes: int
    languages: list[str]  # what the candidate may choose; one entry once chosen


class JoinOut(BaseModel):
    url: str
    token: str
    room: str
    minutes: int
    seconds_left: int
    language: str


class TurnOut(BaseModel):
    seq: int
    speaker: str
    question_id: str | None
    text: str
    offset_ms: int


class TranscriptOut(BaseModel):
    interview_id: int
    application_ref: str
    status: str
    end_reason: str | None
    scheduled_at: str
    consent_at: str | None
    turns: list[TurnOut]
