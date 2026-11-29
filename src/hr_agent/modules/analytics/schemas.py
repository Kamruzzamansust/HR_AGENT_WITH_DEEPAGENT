from typing import Any

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=4000)


class QueryOut(BaseModel):
    views: list[str]
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool


class ColumnOut(BaseModel):
    name: str
    type: str
    meaning: str


class ViewOut(BaseModel):
    view: str
    description: str
    columns: list[ColumnOut]


class MonthlyRequest(BaseModel):
    month: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM; default is the last full month")


class ReportOut(BaseModel):
    month: str
    variant: str
    sections: list[str]
    files: dict[str, str]
    links: dict[str, str]
    headline: dict[str, str]
    highlights: list[str]


class ReportJobOut(BaseModel):
    job_id: int
    month: str
    status: str  # queued | running | done | failed
    report: ReportOut | None = None
    error: str | None = None
