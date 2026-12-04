from pydantic import BaseModel


class ImportOut(BaseModel):
    rows: int
    created: int
    updated: int


class MonthSummary(BaseModel):
    month: str
    days_recorded: int
    by_status: dict[str, int]
    late_dates: list[str]
    missing_checkout_dates: list[str]
    overtime_minutes: int
    worked_minutes: int
    note: str
