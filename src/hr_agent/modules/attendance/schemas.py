from pydantic import BaseModel


class ImportOut(BaseModel):
    rows: int
    created: int
    updated: int


class MonthSummary(BaseModel):
    month: str
    days_recorded: int
    by_status: dict[str, int]
    late_dates: list[str]
    missing_checkout_dates: list[str]
    overtime_minutes: int
    worked_minutes: int
    note: str


class RosterDay(BaseModel):
    date: str
    shift_id: int | None
    shift: str | None
    day_off: bool
    rostered: bool


class RosterPerson(BaseModel):
    employee_code: str
    employee_name: str
    days: list[RosterDay]


class ShiftOption(BaseModel):
    id: int
    name: str
    start: str | None
    end: str | None


class RosterWeek(BaseModel):
    start: str
    end: str
    dates: list[str]
    shifts: list[ShiftOption]
    closed_months: list[str]
    people: list[RosterPerson]


class MyRosterDay(BaseModel):
    date: str
    shift: str | None
    start: str | None
    end: str | None
    day_off: bool


class MyRoster(BaseModel):
    start: str
    days: list[MyRosterDay]


class RosterSaved(BaseModel):
    saved: int
    cleared: int
    people: int


class OvertimeRow(BaseModel):
    employee_code: str
    employee_name: str
    recorded: int
    approved: int
    counted: int
    eligible: bool
    waiting: int


class OvertimeMonth(BaseModel):
    month: str
    closed: bool
    requires_approval: bool
    rule: str
    people: list[OvertimeRow]


class OvertimeApproved(BaseModel):
    employee_code: str
    month: str
    days: int
    minutes: int


class HomeOfficeRow(BaseModel):
    id: int
    start_date: str
    end_date: str
    days: int
    reason: str
    status: str
    created_at: str


class HomeOfficeMine(BaseModel):
    enabled: bool
    max_days_per_month: int
    used_this_month: int
    requests: list[HomeOfficeRow]


class HomeOfficeSent(BaseModel):
    home_office_id: int
    approval_id: int
    status: str
    days: int
    approver: str


class HomeOfficeCancelled(BaseModel):
    cancelled: bool
    home_office_id: int


class HomeOfficePolicyOut(BaseModel):
    enabled: bool
    max_days_per_month: int
