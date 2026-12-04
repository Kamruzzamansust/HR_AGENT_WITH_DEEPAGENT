"""Opening a leave year: the balance rows a person needs, made from the leave policies when first needed (checking, applying or viewing).

- Every policy with a yearly quota gives a row, if it applies to the person (some are for one gender only).
- Annual leave is pro-rated from the join date in the person's first year. The other quotas are not pro-rated.
- Carry-forward: once the previous year is over, its unused annual leave (entitled - used - pending) is added, up to the policy's
  carry_forward_max, exactly once (`carried_forward` records it). Before the year starts, the row has no carry-forward yet, so a
  January request can be made in December.

Rows are created with ON CONFLICT DO NOTHING and the carry-forward with `WHERE carried_forward IS NULL`, so concurrent callers agree.
"""
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.core import clock, db


def annual_prorata(quota: int, join: date, year: int) -> int:
    """The annual quota for the part of `year` from the join date (whole year if they joined earlier)."""
    start = max(join, date(year, 1, 1))
    return round(quota * ((date(year, 12, 31) - start).days + 1) / (366 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 365))


async def ensure(s: AsyncSession, employee_id: int, year: int, *, carry: bool = True) -> None:
    """Make sure `employee_id` has this year's balance rows (in the caller's transaction). `carry=False` skips the carry-forward step."""
    e = (await s.execute(text("select join_date, gender, status, exit_date from hr.employees where id=:i"), {"i": employee_id})).first()
    if not e or e[0].year > year or (e[3] and e[3].year < year):
        return  # not employed in that year
    policies = (await s.execute(text("select leave_type, annual_quota, gender, carry_forward_max from hr.leave_policies where annual_quota is not null"))).all()
    for leave_type, quota, gender, _cf in policies:
        if gender and gender != e[1]:
            continue
        entitled = annual_prorata(quota, e[0], year) if leave_type == "annual" else quota
        await s.execute(text("insert into hr.leave_balances (employee_id, leave_type, year, entitled, used, pending) values (:e,:t,:y,:n,0,0) "
                             "on conflict (employee_id, leave_type, year) do nothing"), {"e": employee_id, "t": leave_type, "y": year, "n": entitled})
    if carry and year <= clock.today().year:  # the previous year is over: carry forward once
        cf_max = next((cf for t, _q, _g, cf in policies if t == "annual"), 0)
        prev_sql = text("select entitled, used, pending from hr.leave_balances where employee_id=:e and leave_type='annual' and year=:y")
        prev = (await s.execute(prev_sql, {"e": employee_id, "y": year - 1})).first()
        if not prev and e[0].year <= year - 1:  # employed last year but never opened leave then: make that year's row (one year back only)
            await ensure(s, employee_id, year - 1, carry=False)
            prev = (await s.execute(prev_sql, {"e": employee_id, "y": year - 1})).first()
        carry = min(cf_max, max(prev[0] - prev[1] - prev[2], 0)) if prev else 0
        await s.execute(text("update hr.leave_balances set entitled = entitled + :c, carried_forward = :c "
                             "where employee_id=:e and leave_type='annual' and year=:y and carried_forward is null"), {"c": carry, "e": employee_id, "y": year})


async def ensure_now(employee_id: int, year: int) -> None:
    """`ensure` in its own short transaction (for read paths that do not otherwise write)."""
    async with db.session() as s, s.begin():
        await ensure(s, employee_id, year)
