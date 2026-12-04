from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DecideRequest(BaseModel):
    decision: Literal["approve", "reject"]
    reason: str | None = Field(default=None, max_length=200)


class DecideOut(BaseModel):
    id: int
    status: str


class MyRequest(BaseModel):
    id: int
    type: str
    status: str
    created_at: str
    decided_at: str | None


class ApprovalView(BaseModel):
    """Common fields plus whatever the request type's handler shows the approver (leave dates, candidate summary, ...)."""
    model_config = ConfigDict(extra="allow")
    id: int
    type: str
    status: str | None = None
    required_role: str
    created_at: str
    expires_at: str | None = None
