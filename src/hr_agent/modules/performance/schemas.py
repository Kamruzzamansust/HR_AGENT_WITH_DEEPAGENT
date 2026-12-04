from datetime import date
from typing import Literal

from pydantic import Base64Bytes, BaseModel, Field

_CODE = r"^EMP-\d{1,6}$"


class AssignTraining(BaseModel):
    employee_code: str = Field(pattern=_CODE)
    programme: str = Field(min_length=2, max_length=80)
    due_date: date


class UpdateTraining(BaseModel):
    status: Literal["in_progress", "completed"]
    completed_on: date | None = None


class ProposePipUpdate(BaseModel):
    employee_code: str = Field(pattern=_CODE)
    action: Literal["complete", "extend"]
    new_end_date: date | None = None


class ProposePromotion(BaseModel):
    employee_code: str = Field(pattern=_CODE)
    new_designation: str = Field(min_length=2, max_length=80)
    increment_pct: int = Field(ge=1, le=100)
    effective_date: date


# ---- review cycles (reviews.py) -------------------------------------------------------------------------------------------
class CycleIn(BaseModel):
    code: str = Field(min_length=6, max_length=20)
    name: str = Field(min_length=3, max_length=80)
    period_start: date
    period_end: date
    self_due: date
    manager_due: date


class CycleBase(BaseModel):
    code: str
    name: str
    period_start: date
    period_end: date
    self_due: date
    manager_due: date
    status: str


class Cycle(CycleBase):
    forms: int | None = None  # progress counts: HR only
    self_done: int | None = None
    manager_done: int | None = None
    calibrated: int | None = None


class CycleStep(BaseModel):
    code: str
    status: str
    forms: int | None = None
    finalized: int | None = None


class CycleForm(BaseModel):
    id: int
    code: str
    full_name: str
    dept: str | None = None
    manager: str | None = None
    status: str
    self_rating: int | None = None
    manager_rating: int | None = None
    kpi_achievement_pct: int | None = None
    final_rating: int | None = None
    calibration_note: str | None = None
    emp_status: str
    own: bool  # the caller's own review: its outcome is hidden until the cycle closes


class CycleDetail(CycleBase):
    forms: list[CycleForm]
    rating_spread: dict[str, dict[str, int]]


class GoalIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    measure: str = Field(min_length=3, max_length=200)
    weight: int
    progress: int = 0
    status: str = "active"
    parent_goal_id: int | None = None  # one of your manager's goals in the same cycle


class GoalOut(BaseModel):
    id: int
    title: str
    measure: str
    weight: int
    progress: int
    status: str
    parent_goal_id: int | None = None
    parent_title: str | None = None
    last_checkin: str | None = None


class ReviewView(BaseModel):
    form_id: int
    status: str
    self_rating: int | None = None
    self_comment: str | None = None
    self_submitted_at: str | None = None
    manager_rating: int | None = None  # the employee sees these once the cycle is closed
    manager_comment: str | None = None
    kpi_achievement_pct: int | None = None
    final_rating: int | None = None
    calibration_note: str | None = None
    goals: list[GoalOut]


class MyReview(ReviewView):
    cycle: CycleBase


class FormView(ReviewView):
    cycle: str
    cycle_status: str
    self_due: date
    employee_code: str
    full_name: str
    reviewer: bool  # the caller is this person's reviewer (else: HR reading)
    has_reviewer: bool  # false at the top of the organisation: the HR manager sets the final rating directly
    can_finalize: bool  # the caller may set the final rating now


class TeamRow(BaseModel):
    form_id: int
    employee_code: str
    full_name: str
    status: str
    self_rating: int | None = None
    manager_rating: int | None = None
    final_rating: int | None = None
    goals: int


class SelfReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=20, max_length=1000)


class ManagerReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    kpi_achievement_pct: int = Field(ge=0, le=150)
    comment: str = Field(min_length=20, max_length=1000)


class CalibrateIn(BaseModel):
    final_rating: int = Field(ge=1, le=5)
    note: str | None = Field(default=None, max_length=300)


class CycleEdit(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    period_start: date
    period_end: date
    self_due: date
    manager_due: date


class ReviewerIn(BaseModel):
    reviewer_code: str = Field(pattern=_CODE)


class FormStep(BaseModel):
    form_id: int
    status: str


class GoalSaved(BaseModel):
    goal_id: int
    status: str


class Calibrated(BaseModel):
    form_id: int
    final_rating: int


class Programme(BaseModel):
    name: str
    category: str
    mandatory: bool
    duration_hours: int


# ---- phase D: goal check-ins, feedback, enrolment, certificates, budgets --------------------------------
class ManagerGoal(BaseModel):
    id: int
    title: str
    measure: str


class CheckinIn(BaseModel):
    progress: int = Field(ge=0, le=100)
    note: str = Field(min_length=3, max_length=500)


class Checkin(BaseModel):
    progress: int
    note: str
    at: str
    by: str


class FeedbackIn(BaseModel):
    employee_code: str = Field(pattern=r"^EMP-\d{1,6}$")
    kind: Literal["recognition", "suggestion"]
    text: str = Field(min_length=3, max_length=500)


class FeedbackNote(BaseModel):
    kind: str
    text: str
    at: str
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
    model_config = {"populate_by_name": True}


class Request360In(BaseModel):
    employee_code: str = Field(pattern=r"^EMP-\d{1,6}$")
    respondent_codes: list[str] = Field(min_length=1, max_length=5)


class Answer360In(BaseModel):
    strengths: str = Field(default="", max_length=1000)
    improve: str = Field(default="", max_length=1000)
    rating: int | None = Field(default=None, ge=1, le=5)
    decline: bool = False


class Pending360(BaseModel):
    request_id: int
    cycle_code: str
    cycle_name: str
    about: str
    about_code: str


class Answer360(BaseModel):
    model_config = {"populate_by_name": True}
    from_: str | None = Field(default=None, alias="from")
    status: str | None = None
    strengths: str | None
    improve: str | None
    rating: int | None


class Results360(BaseModel):
    asked: int
    answered: int
    min_answers_to_show: int
    cycle_open: bool
    visible: bool
    answers: list[Answer360]


class Course(BaseModel):
    program_id: int
    name: str
    category: str
    mandatory: bool
    duration_hours: int
    cost: int
    provider: str | None
    my_status: str | None


class EnrolIn(BaseModel):
    program_id: int
    reason: str = Field(min_length=3, max_length=200)


class MyTraining(BaseModel):
    record_id: int
    programme: str
    status: str
    due_date: str
    completed_on: str | None
    has_certificate: bool
    certificate_expires: str | None


class CertificateIn(BaseModel):
    """The file base64 encoded, in the body (never the URL)."""
    file: Base64Bytes
    expires: date | None = None


class BudgetIn(BaseModel):
    department_code: str = Field(max_length=10)
    year: int = Field(ge=2000, le=2100)
    amount: int = Field(ge=0, le=1_000_000_000)


class BudgetRow(BaseModel):
    department_code: str
    department: str
    year: int
    budget: int | None
    committed: int
    pending: int
    remaining: int | None

