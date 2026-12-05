from datetime import date, datetime

from pydantic import BaseModel, Field

_TEXT = Field(min_length=20, max_length=4000)


class PolicyIn(BaseModel):
    reply_days: int
    hearing_notice_days: int
    suspension_max_days: int
    penalty_suspension_max_days: int
    appeal_days: int
    increment_hold_max_months: int


class ReportIn(BaseModel):
    employee_code: str = Field(min_length=2, max_length=20)
    allegation: str = _TEXT


class MyReport(BaseModel):
    id: int
    employee_code: str
    employee_name: str
    created_at: str
    state: str  # open | closed


class AssignIn(BaseModel):
    officer_code: str = Field(min_length=2, max_length=20)


class ChargeIn(BaseModel):
    charge_text: str = _TEXT
    reply_days: int | None = None


class SuspendIn(BaseModel):
    start: date
    days: int


class HearingIn(BaseModel):
    at: datetime
    place: str = Field(min_length=3, max_length=120)


class ReportText(BaseModel):
    report_text: str = _TEXT


class DecideIn(BaseModel):
    outcome: str
    note: str = _TEXT
    last_working_day: date | None = None
    penalty_days: int | None = None
    new_designation: str | None = Field(default=None, max_length=100)  # demotion
    new_gross: int | None = None  # demotion
    effective_date: date | None = None  # demotion: the 1st of a month
    hold_months: int | None = None  # withheld increment


class AppealIn(BaseModel):
    grounds: str = _TEXT


class AppealDecisionIn(BaseModel):
    result: str  # upheld | reduced | overturned
    note: str = _TEXT
    new_outcome: str | None = None  # when reduced: warning or censure


class CloseIn(BaseModel):
    reason: str = _TEXT


class ReplyIn(BaseModel):
    reply_text: str = _TEXT


class CaseRow(BaseModel):
    id: int
    employee_code: str
    employee_name: str
    source: str
    status: str
    officer: str | None = None
    reply_due_on: str | None = None
    replied: bool
    reply_overdue: bool
    suspended: bool
    hearing_at: str | None = None
    outcome: str | None = None
    created_at: str


class CaseEvent(BaseModel):
    step: str
    note: str | None = None
    at: str
    by: str | None = None


class CaseFile(CaseRow):
    raised_by: str
    allegation: str
    charge_text: str | None = None
    charged_at: str | None = None
    charge_received_at: str | None = None
    reply_text: str | None = None
    replied_at: str | None = None
    suspended_from: str | None = None
    suspended_until: str | None = None
    hearing_place: str | None = None
    enquiry_report: str | None = None
    outcome_note: str | None = None
    decided_at: str | None = None
    decided_by: str | None = None
    termination_status: str | None = None
    approval_status: str | None = None
    increment_withheld_until: str | None = None
    appeal_due_on: str | None = None
    appeal_text: str | None = None
    appealed_at: str | None = None
    appeal_outcome: str | None = None
    appeal_note: str | None = None
    appeal_decided_at: str | None = None
    can_hear_appeal: bool = False
    events: list[CaseEvent]


class MyCase(BaseModel):
    id: int
    status: str
    charge_text: str | None = None
    charged_at: str | None = None
    charge_signature_id: int | None = None
    charge_signature_status: str | None = None
    reply_due_on: str | None = None
    reply_text: str | None = None
    replied_at: str | None = None
    can_reply: bool
    suspended_from: str | None = None
    suspended_until: str | None = None
    hearing_at: str | None = None
    hearing_place: str | None = None
    outcome: str | None = None
    outcome_note: str | None = None
    decided_at: str | None = None
    appeal_due_on: str | None = None
    appeal_text: str | None = None
    appealed_at: str | None = None
    can_appeal: bool = False
    appeal_outcome: str | None = None
    appeal_note: str | None = None
