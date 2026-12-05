from pydantic import BaseModel, Field


class SignatureOut(BaseModel):
    id: int
    kind: str
    subject_id: int
    title: str
    document_sha256: str
    status: str
    signed_name: str | None = None
    signed_at: str | None = None
    created_at: str


class SignatureRow(SignatureOut):
    employee_code: str
    employee_name: str


class SignIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    code: str = Field(pattern=r"^\s*\d{6}\s*$")


class CodeSent(BaseModel):
    id: int
    sent: bool
    expires_in_minutes: int


class Signed(BaseModel):
    id: int
    status: str
    signed_at: str
    document_sha256: str


class Evidence(SignatureOut):
    employee_code: str
    signed_from: str | None = None
    file_intact: bool
