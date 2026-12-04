from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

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


class Note(BaseModel):
    body: str
    at: datetime
    author: str


class CaseFile(CaseOut):
    employee_name: str
    department: str | None = None
    officer: str
    officer_code: str
    notes: list[Note]


class NoteIn(BaseModel):
    body: str = Field(min_length=3, max_length=4000)


class ReassignIn(BaseModel):
    officer_code: str = Field(pattern=r"^EMP-\d{1,6}$")


class Officer(BaseModel):
    employee_code: str
    full_name: str


class CaseStep(BaseModel):
    case_code: str
    status: str | None = None
    acknowledged: bool | None = None
    noted: bool | None = None
    reassigned: bool | None = None
