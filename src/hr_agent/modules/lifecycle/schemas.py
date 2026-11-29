from datetime import date, datetime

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
    annual_leave_days_available: int | None
    has_open_offboarding: bool
    note: str


class OnboardingStarted(BaseModel):
    workflow_id: int
    kind: str
    employee_code: str
    tasks: int
    join_date: date
