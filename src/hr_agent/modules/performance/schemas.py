from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

_CODE = r"^EMP-\d{1,6}$"


class AssignTraining(BaseModel):
    employee_code: str = Field(pattern=_CODE)
    programme: str = Field(min_length=2, max_length=80)
    due_date: date


class UpdateTraining(BaseModel):
    status: Literal["in_progress", "completed"]
    completed_on: date | None = None


class ProposePipUpdate(BaseModel):
    employee_code: str = Field(pattern=_CODE)
    action: Literal["complete", "extend"]
    new_end_date: date | None = None


class ProposePromotion(BaseModel):
    employee_code: str = Field(pattern=_CODE)
    new_designation: str = Field(min_length=2, max_length=80)
    increment_pct: int = Field(ge=1, le=100)
    effective_date: date
