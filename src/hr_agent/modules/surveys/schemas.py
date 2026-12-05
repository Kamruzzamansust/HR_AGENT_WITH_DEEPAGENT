from datetime import date

from pydantic import BaseModel, Field


class QuestionIn(BaseModel):
    kind: str
    text: str = Field(min_length=5, max_length=200)


class SurveyIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    intro: str = Field(default="", max_length=1000)
    questions: list[QuestionIn] = Field(min_length=1, max_length=20)
    closes_on: date


class Question(BaseModel):
    key: str
    kind: str
    text: str


class SurveyOut(BaseModel):
    id: int
    title: str
    intro: str
    questions: list[Question]
    status: str
    opens_on: str | None = None
    closes_on: str
    responses: int | None = None  # HR list: how many answered so far; None while fewer than 5
    answered: bool | None = None  # my open surveys


class AnswersIn(BaseModel):
    answers: dict[str, int | str] = Field(max_length=20)
