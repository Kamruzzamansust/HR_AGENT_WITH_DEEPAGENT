from pydantic import BaseModel, Field


class Acknowledge(BaseModel):
    note: str | None = Field(default=None, max_length=200, description="Optional short note for the record (no personal or medical detail)")
