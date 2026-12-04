from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

LeaveType = Literal["annual", "casual", "sick", "maternity", "paternity", "unpaid", "compensatory"]


class Balance(BaseModel):
    leave_type: str
    year: int
    entitled: float  # days, in halves
    used: float
    pending_or_upcoming: float
    available: float


class LeaveRequestRow(BaseModel):
    id: int
    leave_type: str
    start_date: str
    end_date: str
    days: float
    half_day: bool = False
    status: str


class LeaveIn(BaseModel):
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=200)  # ignored for sick leave (health data is not stored)
    half_day: bool = False  # half of one day (start = end) of annual, casual or sick leave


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


class CreditRow(BaseModel):
    id: int
    employee_code: str
    employee_name: str
    leave_type: str
    kind: str
    days: int
    year: int | None
    work_date: str | None
    expires_on: str | None
    reason: str
    status: str
    created_at: str
    days_left: int | None = None


class MyCredits(BaseModel):
    offered: bool
    expires_after_days: int | None
    min_worked_minutes: int | None
    credits: list[CreditRow]


class ClaimIn(BaseModel):
    work_date: date
    note: str | None = Field(default=None, max_length=200)


class CreditIn(BaseModel):
    employee_code: str = Field(max_length=12)
    leave_type: LeaveType
    days: int = Field(ge=1, le=30)
    year: int | None = Field(default=None, ge=2000, le=2100)
    reason: str = Field(min_length=5, max_length=200)


class CreditSent(BaseModel):
    credit_id: int
    approval_id: int
    status: str
    approver: str
    expires_on: str | None


class CompRules(BaseModel):
    expires_after_days: int = Field(ge=7, le=365)
    min_worked_minutes: int = Field(ge=60, le=720)
