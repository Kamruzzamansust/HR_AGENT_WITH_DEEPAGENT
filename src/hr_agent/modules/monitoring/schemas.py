from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class Acknowledge(BaseModel):
    note: str | None = Field(default=None, max_length=200, description="Optional short note for the record (no personal or medical detail)")


class MonitorRow(BaseModel):
    monitor: str
    open_findings: int
    last_run: datetime | None = None
    last_status: str
    last_found: int | None = None


class Finding(BaseModel):
    id: int
    monitor: str
    employee_code: str | None = None
    ref: str | None = None
    severity: str
    detail: str
    data: Any = None  # the detector's facts behind the finding
    rules_version: str | None = None
    status: str
    first_seen: datetime
    last_seen: datetime
    acknowledged: bool
    note: str | None = None


class Acknowledged(BaseModel):
    id: int
    status: str


class RunResult(BaseModel):
    monitor: str
    found: int
    new: int
    resolved: int
