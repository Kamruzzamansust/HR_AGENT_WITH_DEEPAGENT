from datetime import date

from pydantic import Base64Bytes, BaseModel, Field


class DependantIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    relation: str = Field(pattern="^(spouse|child)$")
    birth_date: date


class DependantOut(BaseModel):
    id: int
    full_name: str
    relation: str
    birth_date: str
    status: str


class DependantPending(DependantOut):
    employee_code: str
    employee_name: str


class VerifyIn(BaseModel):
    verified: bool


class ClaimIn(BaseModel):
    """The receipt base64 encoded, in the body (never the URL)."""
    kind: str = Field(pattern="^(expense|medical)$")
    category: str = Field(max_length=20)
    spent_on: date
    amount: int = Field(ge=1, le=10_000_000)
    description: str = Field(min_length=3, max_length=200)
    dependant_id: int | None = None
    receipt: Base64Bytes


class ClaimOut(BaseModel):
    id: int
    kind: str
    category: str
    spent_on: str
    amount: int
    description: str
    status: str
    waiting_for: str | None
    paid_with: str | None
    created_at: str
    for_whom: str
    employee_code: str
    employee_name: str


class MyBenefits(BaseModel):
    offered: bool
    expense_max_per_claim: int
    medical_yearly_cap: int
    medical_used_this_year: int
    claim_within_days: int
    categories: dict[str, list[str]]
    dependants: list[DependantOut]
    claims: list[ClaimOut]


class ClaimSent(BaseModel):
    claim_id: int
    approval_id: int
    status: str
    approver: str


class LoanIn(BaseModel):
    amount: int = Field(ge=1, le=10_000_000)
    months: int = Field(ge=1, le=36)
    reason: str = Field(min_length=3, max_length=200)


class LoanOut(BaseModel):
    id: int
    employee_code: str
    employee_name: str
    amount: int
    months: int
    instalment: int
    reason: str
    status: str
    paid_with: str | None
    created_at: str
    repaid: int
    remaining: int


class MyLoans(BaseModel):
    offered: bool
    max_amount: int
    max_months: int
    max_instalment: int
    loans: list[LoanOut]


class LoanSent(BaseModel):
    loan_id: int
    approval_id: int
    status: str
    instalment: int
    approver: str


class PlanIn(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    kind: str = Field(pattern="^(health|life|allowance)$")
    employee_share: int = Field(default=0, ge=0, le=1_000_000)
    allowance: int = Field(default=0, ge=0, le=1_000_000)
    description: str = Field(default="", max_length=300)


class PlanOut(BaseModel):
    id: int
    name: str
    kind: str
    employee_share: int
    allowance: int
    description: str
    active: bool


class WindowIn(BaseModel):
    opens_on: date
    closes_on: date


class WindowOut(BaseModel):
    id: int
    opens_on: str
    closes_on: str
    open_now: bool


class Nominee(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    relation: str = Field(min_length=2, max_length=30)
    share: int = Field(ge=1, le=100)


class EnrolIn(BaseModel):
    plan_id: int
    dependant_ids: list[int] = Field(default_factory=list, max_length=20)
    nominees: list[Nominee] = Field(default_factory=list, max_length=5)
    life_event: str | None = Field(default=None, max_length=200)


class LeavePlanIn(BaseModel):
    plan_id: int
    life_event: str | None = Field(default=None, max_length=200)


class EnrolmentOut(BaseModel):
    id: int
    plan_id: int
    plan: str
    kind: str
    action: str  # join | leave (a leave row ends cover and costs nothing)
    dependants: int
    reason: str
    status: str
    starts: str | None
    ends: str | None
    monthly_deduction: int
    monthly_allowance: int
    employee_code: str
    employee_name: str
    dependant_ids: list[int] | None = None
    nominees: list[dict] | None = None


class EnrolmentSent(BaseModel):
    enrolment_id: int
    status: str
    approval_id: int | None
    approver: str | None


class MyPlans(BaseModel):
    window: dict[str, str] | None
    new_joiner_until: str | None
    plans: list[PlanOut]
    enrolments: list[EnrolmentOut]


class ProvisionPerson(BaseModel):
    employee_code: str
    employee_name: str
    years: int
    base: int
    amount: int
    previous: int
    change: int


class Provision(BaseModel):
    period: str
    as_of: str
    liability: int
    previous: int
    movement: int
    people: list[ProvisionPerson]
    note: str
