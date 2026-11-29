"""Company calendar: today's date (patchable in tests) and the work week. One place, so every module agrees."""
from datetime import date

WEEKLY_OFF = {4, 5}  # Python weekday(): Friday, Saturday (work week Sunday-Thursday)


def today() -> date:
    return date.today()


def is_work_day(d: date, holidays: set[date]) -> bool:
    return d.weekday() not in WEEKLY_OFF and d not in holidays
