from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field


class MyRecord(BaseModel):
    employee_code: str
    full_name: str
    email: str | None
    phone: str | None
    department: str | None
    designation: str | None
    manager: str | None
    work_location: str | None
    join_date: str | None
    employment_type: str | None
    status: str


class PhoneIn(BaseModel):
    phone: str = Field(min_length=7, max_length=20)


class Card(BaseModel):
    """A directory row. HR also gets status, join date and employment type."""
    employee_code: str
    full_name: str
    email: str | None
    department: str | None
    designation: str | None
    manager_code: str | None
    manager: str | None
    work_location: str | None
    status: str | None = None
    join_date: str | None = None
    employment_type: str | None = None


class PersonRef(BaseModel):
    employee_code: str
    full_name: str


class Profile(Card):
    """The 360 view. `sections` says which groups the caller may see; absent groups are left out, not blank."""
    sections: list[str]
    direct_reports: list[PersonRef]
    employment: dict | None = None
    history: list[dict] | None = None
    personal: dict | None = None
    documents: list[dict] | None = None
    restricted: dict | None = None


class NewEmployee(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    phone: str = Field(min_length=7, max_length=30)
    gender: Literal["female", "male", "other"]
    date_of_birth: date
    department_code: str
    designation_id: int
    manager_code: str | None = None
    shift_id: int | None = None
    work_location: str = Field(min_length=2, max_length=30)
    join_date: date
    employment_type: Literal["permanent", "contract"]
    contract_end: date | None = None
    nid_number: str | None = Field(default=None, max_length=40)
    tin_number: str | None = Field(default=None, max_length=40)
    bank_account: str | None = Field(default=None, max_length=40)


class Created(BaseModel):
    employee_code: str
    status: str
    warnings: list[str]
    next_step: str


class EmployeeChanges(BaseModel):
    """Plain corrections. Department, designation, manager and status change through a workflow."""
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    work_location: str | None = Field(default=None, min_length=2, max_length=30)
    shift_id: int | None = None
    probation_end: date | None = None
    contract_end: date | None = None


class OrgNode(BaseModel):
    employee_code: str
    full_name: str
    designation: str | None
    department: str | None
    manager_code: str | None


class MasterData(BaseModel):
    departments: list[dict]
    designations: list[dict]
    shifts: list[dict]
    holidays: list[dict]
    skills: list[dict]


class DepartmentIn(BaseModel):
    code: str = Field(min_length=2, max_length=10, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=80)


class DesignationIn(BaseModel):
    title: str = Field(min_length=2, max_length=80)
    department_code: str | None = None
    level: int = Field(ge=1, le=5)
    gross_min: int = Field(ge=0)
    gross_max: int = Field(ge=0)


class ShiftIn(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    start_time: time
    end_time: time


class HolidayIn(BaseModel):
    day: date
    name: str = Field(min_length=2, max_length=80)


class SkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    category: str = Field(min_length=2, max_length=30)


class JobOn(BaseModel):
    """A person's job on a date, from the effective-dated record. `gross` only for people who may read pay (and for the person)."""
    employee_code: str
    full_name: str | None = None
    department_code: str | None = None
    department: str | None = None
    designation: str | None = None
    manager_code: str | None = None
    manager: str | None = None
    shift: str | None = None
    work_location: str | None = None
    since: str | None = None
    change: str | None = None
    gross: int | None = None


class PersonOn(JobOn):
    date: str
    employed: bool
    pay_policy_version: int | None = None
    note: str | None = None


class OrgOn(BaseModel):
    date: str
    people: list[JobOn]
    pay_policy_version: int | None
    note: str


class JobRecord(BaseModel):
    valid_from: str
    valid_to: str | None
    department: str | None
    designation: str | None
    manager_code: str | None
    manager: str | None
    shift: str | None
    work_location: str
    change: str
