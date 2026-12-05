from typing import Any

from pydantic import BaseModel, Field


class ReportIn(BaseModel):
    report_key: str | None = Field(default=None, max_length=40)  # a library report; None: a builder report
    spec: dict[str, Any] = Field(default_factory=dict)  # builder spec (view, columns, filters, sort, limit) or person-level options (year, month)


class ExportIn(ReportIn):
    format: str = Field(pattern="^(csv|xlsx|pdf)$")


class SaveIn(ReportIn):
    name: str = Field(min_length=2, max_length=120)
    shared_role: str | None = Field(default=None, max_length=20)


class ScheduleIn(BaseModel):
    saved_report_id: int
    frequency: str = Field(pattern="^(weekly|monthly)$")
    day: int
    format: str = Field(pattern="^(csv|xlsx|pdf)$")


class ScheduleChange(BaseModel):
    active: bool | None = None
    remove: bool = False


class LibraryItem(BaseModel):
    key: str
    title: str
    description: str
    people: bool
    params: list[str]
    spec: dict[str, Any] | None


class RunOut(BaseModel):
    title: str
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    people: bool


class ExportOut(BaseModel):
    id: int
    title: str
    format: str
    rows: int
    created_at: str
    file_name: str
    truncated: bool | None = None
    scheduled: bool | None = None


class SavedOut(BaseModel):
    id: int
    name: str
    report_key: str | None
    spec: dict[str, Any]
    shared_role: str | None
    mine: bool
    owner: str | None
    updated_at: str
    runnable: bool
    schedule_id: int | None


class ScheduleOut(BaseModel):
    id: int
    saved_report_id: int
    name: str
    frequency: str
    day: int
    format: str
    next_run_on: str
    active: bool
    last_run_at: str | None
    last_status: str | None
