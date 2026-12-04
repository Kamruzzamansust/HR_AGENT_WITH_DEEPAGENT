"""Company calendar and clock (Asia/Dhaka): today's date, the current time and the work week. One place, so every module agrees.

Timestamps are stored as `timestamptz`. Code uses `now()` (aware, company time) instead of `datetime.now()`, and `local()` for a time a
person typed (a naive time means company time). `today()` is patchable in tests.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

TZ_NAME = "Asia/Dhaka"
TZ = ZoneInfo(TZ_NAME)
WEEKLY_OFF = {4, 5}  # Python weekday(): Friday, Saturday (work week Sunday-Thursday)


def now() -> datetime:
    return datetime.now(TZ)


def today() -> date:
    return now().date()


def local(dt: datetime) -> datetime:
    """A naive time is company time; an aware one is converted to it."""
    return dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt.astimezone(TZ)


def is_work_day(d: date, holidays: set[date]) -> bool:
    return d.weekday() not in WEEKLY_OFF and d not in holidays
