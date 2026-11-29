from datetime import datetime

from pydantic import BaseModel, Field


class Period(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)


class RunSummary(BaseModel):
    id: int
    period: str
    status: str
    rules_version: str | None = None
    employees: int
    total_gross: int
    total_net: int
    prepared_at: datetime | None = None
    validated_at: datetime | None = None
    approved_at: datetime | None = None
    handed_off_at: datetime | None = None


class Discrepancy(BaseModel):
    employee_code: str
    kind: str
    difference: int
    detail: str


class DiscrepancyReport(BaseModel):
    period: str
    run_status: str
    rules_version: str
    count: int
    discrepancies: list[Discrepancy]
    note: str


class RunStep(BaseModel):
    period: str
    status: str
    run_id: int | None = None
    records: int | None = None
    employees: int | None = None
    total_gross: int | None = None
    total_net: int | None = None
    note: str | None = None
    left_out: list[dict] | None = None


class Submitted(BaseModel):
    submitted: bool
    approval_id: int
    period: str
    approver: str


class Earnings(BaseModel):
    basic: int
    house_rent: int
    medical: int
    conveyance: int
    gross: int
    overtime_pay: int


class Deductions(BaseModel):
    absence: int
    tax: int
    other: int


class Slip(BaseModel):
    period: str
    month_name: str
    employee_code: str
    employee_name: str | None = None
    department: str | None = None
    designation: str
    status: str
    rules_version: str | None = None
    earnings: Earnings
    deductions: Deductions
    net_pay: int
    days_unpaid: int
    overtime_hours: float
    currency: str
