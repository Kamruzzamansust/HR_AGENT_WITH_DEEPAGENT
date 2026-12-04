from pydantic import BaseModel


class MonthForecast(BaseModel):
    month: str
    headcount: int
    low: int
    high: int
    joiners: float
    leavers: float


class Backtest(BaseModel):
    months_held_out: int
    mean_abs_error_headcount: float
    actual_inside_range: str


class Forecast(BaseModel):
    method: str
    based_on_months: int
    as_of: str
    headcount_now: int
    forecast: list[MonthForecast]
    expected_leavers_in_period: float
    replacement_hires_to_hold_headcount: int
    backtest: Backtest | None = None
    caveat: str


class Statement(BaseModel):
    document: str
    file: str
    version: str
    category: str
    effective_date: str
    section: str
    value: float
    clause: str


class Conflict(BaseModel):
    topic: str
    unit: str
    statements: list[Statement]
    suggested_source: str
    decision: str


class Conflicts(BaseModel):
    checked_topics: int
    active_documents_scanned: int
    superseded_documents_ignored: int
    conflicts: list[Conflict]
