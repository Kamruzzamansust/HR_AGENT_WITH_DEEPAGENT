from typing import Any

from pydantic import BaseModel


class Card(BaseModel):
    key: str
    label: str
    value: int


class Widget(BaseModel):
    key: str
    title: str
    kind: str  # bars | line | table
    columns: list[str]
    rows: list[list[Any]]
    note: str | None = None
