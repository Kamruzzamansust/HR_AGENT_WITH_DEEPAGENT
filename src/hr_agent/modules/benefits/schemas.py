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
