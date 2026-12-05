"""Withheld increments (a disciplinary outcome), read by the pay-revision and promotion checks. No other imports, so payroll can use it."""
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def withheld_until(s: AsyncSession, employee_id: int, on: date) -> date | None:
    """The end of a withheld increment in force on `on`, or None."""
    return (await s.execute(text("select max(until_date) from hr.increment_holds where employee_id=:e and lifted_at is null and from_date <= :d and until_date >= :d"),
                            {"e": employee_id, "d": on})).scalar()
