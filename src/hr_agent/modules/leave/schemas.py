from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

LeaveType = Literal["annual", "casual", "sick", "maternity", "paternity", "unpaid"]


class Balance(BaseModel):
    leave_type: str
    year: int
    entitled: int
    used: int
    pending_or_upcoming: int
    available: int


class LeaveRequestRow(BaseModel):
    id: int
    leave_type: str
    start_date: str
    end_date: str
    days: int
    status: str


class LeaveIn(BaseModel):
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=200)  # ignored for sick leave (health data is not stored)


class CheckOut(BaseModel):
    """The policy check: `ok`, why not, warnings, the counted days and who approves. Extra fields pass through."""
    model_config = {"extra": "allow"}
    ok: bool
    errors: list[str] = []
    warnings: list[str] = []


class SubmitOut(BaseModel):
    model_config = {"extra": "allow"}
    submitted: bool


class CancelOut(BaseModel):
    model_config = {"extra": "allow"}
    cancelled: bool


class Away(BaseModel):
    employee_code: str
    employee_name: str
    start_date: str
    end_date: str
    status: str
