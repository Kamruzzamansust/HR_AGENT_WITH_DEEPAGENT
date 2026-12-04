from typing import Literal

from pydantic import BaseModel, Field


class TicketIn(BaseModel):
    subject: str = Field(min_length=3, max_length=120)
    details: str = Field(default="", max_length=2000)
    category: Literal["policy", "leave", "attendance", "payroll", "documents", "it_access", "other"] = "policy"


class TicketCreated(BaseModel):
    ticket_id: int
    status: str


class TicketRow(BaseModel):
    ticket_id: int
    subject: str
    category: str
    status: str
    opened: str
    resolved: str | None


class Comment(BaseModel):
    id: int
    body: str
    internal: bool
    at: str
    author: str
    from_hr: bool


class TicketView(BaseModel):
    ticket_id: int
    subject: str
    details: str | None = None
    category: str
    status: str
    priority: str
    opened: str
    due_at: str | None = None
    resolved: str | None = None
    assignee: str | None = None
    assignee_code: str | None = None  # HR only
    employee_code: str | None = None  # HR only
    employee_name: str | None = None
    comments: list[Comment]


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    internal: bool = False


class QueueRow(BaseModel):
    ticket_id: int
    subject: str
    category: str
    status: str
    priority: str
    opened: str
    due_at: str | None = None
    overdue: bool
    first_response_at: str | None = None
    resolved: str | None = None
    employee_code: str
    employee_name: str
    assignee: str | None = None


class TicketUpdate(BaseModel):
    status: Literal["open", "in_progress", "resolved"] | None = None
    priority: Literal["low", "normal", "high"] | None = None
    assignee_code: str | None = Field(default=None, max_length=12)  # "" unassigns


class TeamMember(BaseModel):
    employee_code: str
    full_name: str


class Commented(BaseModel):
    ticket_id: int
    commented: bool


class Updated(BaseModel):
    ticket_id: int
    updated: bool
