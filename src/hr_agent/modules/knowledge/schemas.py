from datetime import date

from pydantic import Base64Bytes, BaseModel, Field


class PolicyRow(BaseModel):
    id: int
    title: str
    category: str
    version: str
    effective_date: date
    is_active: bool
    classification: str
    allowed_roles: list[str]
    index_status: str
    uploaded_at: str | None = None
    supersedes_id: int | None = None
    file_type: str
    requires_ack: bool
    ack_due_on: str | None = None
    ack_signature: bool = False
    acknowledged: bool  # by the caller


class PolicyUpload(BaseModel):
    """Metadata and the file (base64) in one JSON body."""
    title: str = Field(min_length=3, max_length=200)
    category: str = Field(min_length=2, max_length=40)
    version: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9._-]+$")
    effective_date: date
    classification: str = "internal"
    allowed_roles: list[str] = Field(min_length=1, max_length=10)
    supersedes_id: int | None = None  # the active document this version replaces
    requires_ack: bool = False  # readers must confirm they have read it once it is active
    file: Base64Bytes


class IndexState(BaseModel):
    id: int
    index_status: str


class Letter(BaseModel):
    letter: str  # markdown, rendered as text by the frontend (never as HTML)
    status: str


class AckRequirement(BaseModel):
    requires_ack: bool
    due_on: date | None = None
    signature: bool = False


class Pending(BaseModel):
    employee_code: str
    full_name: str
    department: str | None = None


class AckStatus(BaseModel):
    id: int
    title: str
    version: str
    requires_ack: bool
    ack_due_on: str | None = None
    ack_signature: bool = False
    overdue: bool = False
    expected: int
    acknowledged: int
    pending: list[Pending]
