"""Period locks (S1). Once a month's payroll run is approved by the HR manager (and after it is handed to Finance), nothing dated in that
month changes: attendance, leave, overtime, rosters, compensatory days, salary and job history. A validated run still takes changes:
they show as discrepancies and the officer recalculates. A correction goes into a later, open month (an arrear or an adjustment). Services call these checks
inside their own transaction, so a run handed off at the same moment is seen."""
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.core.errors import Conflict


async def closed_months(s: AsyncSession, start: date, end: date) -> list[tuple[int, int]]:
    """Months between start and end (inclusive) whose run is approved or handed to Finance."""
    rows = await s.execute(text("select year, month from hr.payroll_runs where status in ('approved','handed_to_finance') and (year, month) >= (:sy, :sm) "
                                "and (year, month) <= (:ey, :em) order by year, month"), {"sy": start.year, "sm": start.month, "ey": end.year, "em": end.month})
    return [(r[0], r[1]) for r in rows]


def message(what: str, months: list[tuple[int, int]]) -> str:
    named = ", ".join(f"{y}-{m:02d}" for y, m in months)
    return f"{what} falls in {named}, whose payroll is already approved or handed to Finance. Record the correction in an open month (an arrear or an adjustment)."


async def ensure_open(s: AsyncSession, start: date, end: date | None = None, what: str = "This change") -> None:
    months = await closed_months(s, start, end or start)
    if months:
        raise Conflict(message(what, months))


async def closed_set(s: AsyncSession) -> set[tuple[int, int]]:
    return {(r[0], r[1]) for r in await s.execute(text("select year, month from hr.payroll_runs where status in ('approved','handed_to_finance')"))}


async def is_closed(s: AsyncSession, day: date) -> bool:
    return bool(await closed_months(s, day, day))
