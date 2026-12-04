from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class TaskOut(BaseModel):
    id: int
    title: str
    owner_department: str
    due_date: date
    status: str
    overdue: bool
    completed_at: datetime | None = None
    workflow_id: int | None = None
    workflow_kind: str | None = None
    employee_code: str | None = None


class WorkflowSummary(BaseModel):
    id: int
    kind: str
    employee_code: str
    status: str
    tasks_done: int
    tasks_total: int
    overdue_tasks: int
    started_at: datetime
    completed_at: datetime | None = None


class WorkflowDetail(WorkflowSummary):
    params: dict
    tasks: list[TaskOut]


class StartOnboarding(BaseModel):
    employee_code: str = Field(pattern=r"^EMP-\d{1,6}$")


class ProposeOffboarding(BaseModel):
    employee_code: str = Field(pattern=r"^EMP-\d{1,6}$")
    resignation_date: date
    last_working_day: date | None = None


class ProposeTransfer(BaseModel):
    employee_code: str = Field(pattern=r"^EMP-\d{1,6}$")
    to_department_code: str = Field(max_length=10)
    effective_date: date
    to_manager_code: str | None = Field(default=None, pattern=r"^EMP-\d{1,6}$")


class Proposed(BaseModel):
    """The approval request the HR manager will decide, plus what the proposal says."""
    model_config = {"extra": "allow"}


class CompleteTask(BaseModel):
    note: str | None = Field(default=None, max_length=200)


class CompleteOut(BaseModel):
    task_id: int
    workflow_id: int | None
    workflow_status: str | None
    workflow_completed: bool
    tasks_done: int
    tasks_total: int


class OffboardingPreview(BaseModel):
    employee_code: str
    notice_days: int | None
    tentative_last_working_day: date | None
    annual_leave_days_available: float | None
    has_open_offboarding: bool
    assets_to_return: int
    note: str


class OnboardingStarted(BaseModel):
    workflow_id: int
    kind: str
    employee_code: str
    tasks: int
    join_date: date


class TerminationIn(BaseModel):
    employee_code: str = Field(min_length=3, max_length=12)
    reason: Literal["misconduct", "performance", "redundancy", "other"]
    details: str = Field(min_length=20, max_length=2000)
    last_working_day: date
    notice: Literal["worked", "paid"]


class TerminationReview(BaseModel):
    decision: Literal["forward", "decline"]
    hr_note: str = Field(min_length=5, max_length=1000)


class TerminationStep(BaseModel):
    id: int
    status: str
    employee_code: str | None = None
    approval_id: int | None = None


class TerminationRow(BaseModel):
    id: int
    employee_code: str
    employee_name: str
    reason: str
    details: str
    last_working_day: date
    notice: str
    status: str
    hr_note: str | None = None
    requested_by: str
    reviewed_by: str | None = None
    created_at: datetime
    mine: bool
    separation_type: str
