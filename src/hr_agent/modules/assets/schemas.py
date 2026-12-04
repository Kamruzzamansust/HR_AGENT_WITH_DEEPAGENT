from typing import Literal

from pydantic import BaseModel, Field


class AssetOut(BaseModel):
    id: int
    asset_tag: str
    category: str
    description: str
    serial_no: str | None
    status: str
    holder_code: str | None
    holder_name: str | None
    assigned_on: str | None


class AssetIn(BaseModel):
    asset_tag: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    category: Literal["laptop", "phone", "id_card", "access_card", "licence", "other"]
    description: str = Field(min_length=2, max_length=120)
    serial_no: str | None = Field(default=None, max_length=60)


class AssignIn(BaseModel):
    employee_code: str = Field(pattern=r"^EMP-\d{1,6}$")
    note: str | None = Field(default=None, max_length=200)


class ReturnIn(BaseModel):
    note: str | None = Field(default=None, max_length=200)
    condition: Literal["good", "damaged", "lost"] = "good"


class Moved(BaseModel):
    model_config = {"extra": "allow"}
    id: int
    status: str
