from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ApproveDecision(BaseModel):
    type: Literal["approve"]


class RejectDecision(BaseModel):
    type: Literal["reject"]
    message: str | None = Field(default=None, max_length=500)


class EditedAction(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    args: dict[str, Any]


class EditDecision(BaseModel):
    type: Literal["edit"]
    edited_action: EditedAction


Decision = Annotated[ApproveDecision | RejectDecision | EditDecision, Field(discriminator="type")]


class Resume(BaseModel):
    decisions: list[Decision]


class ThreadCreated(BaseModel):
    thread_id: str


class ThreadItem(BaseModel):
    thread_id: str
    title: str
    created_at: datetime


class ChatMessage(BaseModel):
    role: str
    content: str


class ThreadState(BaseModel):
    messages: list[ChatMessage]
    pending_confirmation: bool
