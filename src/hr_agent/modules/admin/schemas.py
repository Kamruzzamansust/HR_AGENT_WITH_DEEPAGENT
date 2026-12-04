from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

_CODE = r"^EMP-\d{1,6}$"


class AuditRow(BaseModel):
    id: int
    ts: datetime
    role: str | None = None
    action: str
    target: str | None = None
    status: str
    meta: Any = None
    actor_code: str | None = None
    actor_name: str | None = None


class AuditPage(BaseModel):
    items: list[AuditRow]
    total: int
    page: int
    page_size: int


class UserRow(BaseModel):
    user_id: int
    email: str
    role: str
    is_active: bool
    employee_code: str
    full_name: str
    employee_status: str
    role_change_pending: bool


class UserPage(BaseModel):
    items: list[UserRow]
    total: int
    page: int
    page_size: int


class UserIn(BaseModel):
    employee_code: str = Field(pattern=_CODE)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    role: str = "employee"
    reason: str = Field(default="", max_length=120)


class UserChange(BaseModel):
    role: str | None = None
    is_active: bool | None = None
    reason: str = Field(default="", max_length=120)  # required for a privileged role (the HR manager reads it)


class UserResult(BaseModel):
    user_id: int
    role: str | None = None
    approval_id: int | None = None
    status: str


class RetentionRule(BaseModel):
    rule: str
    label: str
    months: int
    due: int


class RetentionView(BaseModel):
    enabled: bool
    rules: list[RetentionRule]
