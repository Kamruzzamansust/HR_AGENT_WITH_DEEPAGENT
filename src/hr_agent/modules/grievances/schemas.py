from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

Category = Literal["Workplace harassment", "Manager-related issues", "Salary dispute", "Workplace conflict", "Discrimination", "Workplace safety", "Unfair treatment", "Other"]


class RegisterRequest(BaseModel):
    category: Category


class RegisteredOut(BaseModel):
    case_code: str
    category: str
    severity: str
    status: str
    acknowledge_by: date
    message: str


class CaseOut(BaseModel):
    case_code: str
    category: str
    severity: str
    status: str
    created_at: datetime
    acknowledged: bool
    acknowledge_by: date | None
    acknowledge_overdue: bool
    resolved_at: datetime | None
    assigned_to_me: bool = False
    employee_code: str | None = None  # only in the officer view for people, never in what the assistant sees


class StatusRequest(BaseModel):
    status: Literal["in_review", "resolved"]
