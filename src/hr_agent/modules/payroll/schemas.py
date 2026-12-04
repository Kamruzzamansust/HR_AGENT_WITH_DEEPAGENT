from datetime import date, datetime
from typing import Literal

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
    additions: int = 0


class Deductions(BaseModel):
    absence: int
    tax: int
    provident_fund: int = 0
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
    employer_provident_fund: int = 0
    days_unpaid: float  # half-day absences count 0.5
    overtime_hours: float
    currency: str


class SlipRow(BaseModel):
    period: str
    year: int
    month: int
    month_name: str
    net_pay: int


class RevisionIn(BaseModel):
    new_gross: int = Field(gt=0)
    effective_date: date
    reason: str = Field(min_length=3, max_length=80)


class StoredRun(BaseModel):
    status: str
    rules_version: str | None = None
    records: int
    matches: int
    employees_with_differences: int


class PreviewOut(BaseModel):
    period: str
    rules_version: str
    employees: int
    total_gross: int
    total_net: int
    left_out: list[dict]
    stored_run: StoredRun | None = None
    lines: list[dict] | None = None  # only for one employee
    model_config = {"extra": "allow"}  # the other money totals


class SettlementLine(BaseModel):
    item: str
    amount: int
    detail: str


class SettlementOut(BaseModel):
    employee_code: str
    separation_type: str
    last_working_day: date
    completed_years: int
    gross: int
    lines: list[SettlementLine]
    total: int
    policy_version: int
    rules_version: str
    note: str


class SettlementIn(BaseModel):
    employee_code: str = Field(min_length=3, max_length=12)
    separation_type: str | None = None  # default: from an approved termination, else resignation
    last_working_day: date | None = None


class SettlementProposed(BaseModel):
    settlement_id: int
    approval_id: int
    total: int
    approver: str


class SettlementRow(BaseModel):
    id: int
    employee_code: str
    employee_name: str
    separation_type: str
    last_working_day: date
    total: int
    status: str
    lines: list[SettlementLine]
    created_at: datetime
    approved_at: datetime | None = None


class AdjustmentLine(BaseModel):
    employee_code: str = Field(min_length=3, max_length=12)
    amount: int = Field(ge=1, le=10_000_000)


class AdjustmentIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    kind: str
    note: str = Field(min_length=3, max_length=200)
    lines: list[AdjustmentLine] = Field(min_length=1, max_length=500)


class AdjustmentProposed(BaseModel):
    approval_id: int | None = None  # None: every line is at or under the approval limit, so it is approved at once
    status: str
    people: int
    total: int
    approver: str | None = None


class AdjustmentRow(BaseModel):
    id: int
    employee_code: str
    employee_name: str
    kind: str
    amount: int
    deduction: bool
    note: str
    status: str
    approval_id: int | None = None


class PolicyOut(BaseModel):
    version: int
    policy: dict
    presets: list[str] = []
    set_by: str | None = None
    set_at: datetime | None = None


class PolicySaved(BaseModel):
    version: int
    changed: bool


class ProvidentFundOut(BaseModel):
    offered: bool
    own: int
    company: int
    months: int
    note: str


class Pay(BaseModel):
    basic: int
    house_rent: int
    medical: int
    conveyance: int
    gross: int
    effective_from: date


class PayBand(BaseModel):
    min: int
    max: int


class Scheduled(BaseModel):
    effective_date: date
    new_gross: int
    reason: str | None = None


class PayChange(BaseModel):
    effective_date: date
    old_gross: int | None = None
    new_gross: int
    reason: str | None = None


class SalaryView(BaseModel):
    employee_code: str
    full_name: str
    designation: str
    pay_band: PayBand
    current: Pay | None = None  # in force today
    scheduled: list[Scheduled]  # agreed, starting later
    history: list[PayChange]


class RevisionOut(BaseModel):
    submitted: bool
    approval_id: int
    status: str
    approver: str
    employee_code: str


class BonusIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    kind: Literal["festival_bonus", "performance_bonus", "profit_bonus"]
    pool: int | None = Field(default=None, ge=1, le=10_000_000_000)  # profit bonus shared equally


class BonusLine(BaseModel):
    employee_code: str
    employee_name: str
    amount: int
    detail: str


class BonusOut(BaseModel):
    kind: str
    year: int
    month: int
    people: int
    total: int
    lines: list[BonusLine]
    separate: list[BonusLine] = []  # HR managers: each sent on its own
    approval_limit: int
    note: str


class TaxYearRow(BaseModel):
    code: str
    rules: dict
    source: str
    set_by: str | None = None
    updated_at: datetime


class TaxYearSaved(BaseModel):
    code: str
    created: bool
    note: str


class TaxProfileRow(BaseModel):
    employee_code: str
    employee_name: str | None = None
    tax_year: str | None = None
    category: str | None = None
    parent_of_disabled: bool
    declared_investment: int


class TaxProjection(BaseModel):
    tax_year: str
    available: bool
    note: str
    model_config = {"extra": "allow"}  # the year's figures when available


class PfReturnIn(BaseModel):
    fund_year: str = Field(pattern=r"^\d{4}-\d{2}$")
    rate: float = Field(gt=0, le=30)


class PfReturnRow(BaseModel):
    fund_year: str
    rate: float
    members: int
    total: int
    credited_by: str | None = None
    credited_at: datetime | None = None
    status: str = "credited"  # pending: waiting for the HR manager


class PfReturnProposed(BaseModel):
    fund_year: str
    rate: float
    members: int
    total: int
    status: str
    approval_id: int


class PaymentDetailsOut(BaseModel):
    employee_code: str
    method: str | None
    routing_number: str | None
    account_number: str | None  # last four only
    wallet_number: str | None  # last four only
    updated_at: str | None
    pending_approval_id: int | None


class PaymentDetailsProposed(BaseModel):
    approval_id: int
    status: str
    employee_code: str


class PaymentFileIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    kind: Literal["bank", "wallet"]


class PaymentFileRequested(BaseModel):
    file_id: int
    approval_id: int
    status: str
    people: int
    total: int
    exceptions: list[str]


class PaymentFileRow(BaseModel):
    id: int
    kind: str
    status: str
    people: int
    total: int
    requested_by: str
    created_at: str
    downloaded_at: str | None
    sha256: str | None
    mine: bool


class ReconcileDiff(BaseModel):
    employee_code: str
    field: str
    old: int
    run: int
    difference: int


class ReconcileOut(BaseModel):
    period: str
    fields: list[str]
    tolerance: int
    compared: int
    people_with_differences: int
    differences: list[ReconcileDiff]
    only_in_old: list[str]
    only_in_run: list[str]
    reconciled: bool
    totals: dict[str, dict[str, int]]


class WppfIn(BaseModel):
    fund_year: str = Field(pattern=r"^\d{4}-\d{2}$")
    net_profit: int = Field(gt=0, le=10**13)


class WppfRow(BaseModel):
    id: int
    fund_year: str
    net_profit: int
    contribution: int
    participation: int
    welfare: int
    foundation: int
    cash: int
    members: int
    share: int
    status: str
    proposed_by: str | None = None
    created_at: str | None = None
    approval_id: int | None = None


class WppfShare(BaseModel):
    employee_code: str
    employee_name: str
    amount: int


class EncashLine(BaseModel):
    employee_code: str
    employee_name: str
    days: float
    amount: int
    detail: str


class EncashmentOut(BaseModel):
    year: int
    leave_type: str
    carry_forward_max: int
    max_days: int
    people: int
    total: int
    already_sent: int  # people already sent for the year (skipped here)
    lines: list[EncashLine]
    separate: list[EncashLine]
    note: str


class EncashmentIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    pay_year: int = Field(ge=2000, le=2100)
    pay_month: int = Field(ge=1, le=12)
