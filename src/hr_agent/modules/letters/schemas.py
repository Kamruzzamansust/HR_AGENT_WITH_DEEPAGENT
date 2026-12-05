from pydantic import BaseModel, Field


class TemplateField(BaseModel):
    name: str = Field(min_length=2, max_length=30)
    label: str = Field(min_length=2, max_length=60)


class TemplateIn(BaseModel):
    key: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=3, max_length=80)
    body: str = Field(min_length=20, max_length=8000)
    fields: list[TemplateField] = Field(default_factory=list, max_length=8)
    requires_signature: bool = False


class TemplateOut(BaseModel):
    id: int
    key: str
    version: int
    name: str
    body: str
    fields: list[TemplateField]
    requires_signature: bool
    active: bool


class LetterIn(BaseModel):
    template_id: int
    employee_code: str = Field(min_length=2, max_length=20)
    fields: dict[str, str] = Field(default_factory=dict, max_length=8)


class Preview(BaseModel):
    template: str
    body: str
    requires_signature: bool


class LetterSent(BaseModel):
    id: int
    status: str
    approval_id: int


class LetterOut(BaseModel):
    id: int
    employee_code: str
    employee_name: str
    template: str
    template_version: int
    status: str
    created_at: str
    issued_at: str | None = None
    signature_id: int | None = None
    signature_status: str | None = None
    signed_at: str | None = None
    requires_signature: bool
    sha256: str | None = None
