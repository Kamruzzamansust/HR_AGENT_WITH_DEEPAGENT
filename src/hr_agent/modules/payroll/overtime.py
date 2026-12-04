"""Overtime that payroll pays (S1), from attendance and the pay policy's `overtime` section. Pure reads; payroll and the approval
screen both use `counted`, so what a manager sees is what is paid.

Per person and month: nothing when overtime is off or the person's designation (as of the month's last day, from the job record) is
above `max_level`; otherwise each day's overtime (only approved days when approval is required), capped per day, then per week. A day
taken as an approved compensatory leave day (`leave/credits.py`) is not overtime at all.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.modules.payroll import policy


async def counted(s: AsyncSession, ot: policy.Overtime, employee_ids: list[int], first: date, last: date) -> dict[int, dict]:
    """{employee_id: {"recorded", "approved", "counted", "eligible"}} in minutes, for [first, last]."""
    out = {e: {"recorded": 0, "approved": 0, "counted": 0, "eligible": False} for e in employee_ids}
    if not employee_ids:
        return out
    levels = dict((await s.execute(text(
        "select a.employee_id, g.level from hr.assignments a join hr.designations g on g.id=a.designation_id where a.employee_id = any(:ids) "
        "and a.valid_from <= :l and (a.valid_to is null or a.valid_to >= :l)"), {"ids": employee_ids, "l": last})).all())
    missing = [e for e in employee_ids if e not in levels]
    if missing:  # no job record (made outside directory.insert): today's designation
        levels.update(dict((await s.execute(text("select e.id, g.level from hr.employees e join hr.designations g on g.id=e.designation_id "
                                                 "where e.id = any(:ids)"), {"ids": missing})).all()))
    weeks: dict[tuple[int, tuple[int, int]], int] = {}
    for eid, day, minutes, approver in await s.execute(text(
            "select a.employee_id, a.work_date, a.overtime_minutes, a.overtime_approved_by_id from hr.attendance_records a where a.employee_id = any(:ids) "
            "and a.work_date between :f and :l and a.overtime_minutes > 0 and not exists (select 1 from hr.leave_credits c where c.employee_id=a.employee_id "
            "and c.work_date=a.work_date and c.kind='worked_day' and c.status='approved') order by a.employee_id, a.work_date"), {"ids": employee_ids, "f": first, "l": last}):
        o = out[eid]
        o["recorded"] += minutes
        if approver is not None:
            o["approved"] += minutes
        if not ot.enabled or levels.get(eid, 99) > ot.max_level or (ot.requires_approval and approver is None):
            continue
        m = min(minutes, ot.daily_cap_minutes) if ot.daily_cap_minutes else minutes
        key = (eid, day - timedelta(days=(day.weekday() + 1) % 7))  # Sunday-to-Saturday week (Bangladesh work week starts Sunday)
        # shortcut: a week that spans two months is capped separately in each, upgrade if the policy needs one cap across months
        if ot.weekly_cap_minutes:
            m = max(0, min(m, ot.weekly_cap_minutes - weeks.get(key, 0)))
        weeks[key] = weeks.get(key, 0) + m
        o["counted"] += m
    for eid, o in out.items():
        o["eligible"] = ot.enabled and levels.get(eid, 99) <= ot.max_level
    return out


def pay(gross: int, minutes: int, ot: policy.Overtime, structure: policy.SalaryStructure) -> int:
    if not minutes:
        return 0
    return round(minutes / 60 * (policy.base_amount(gross, ot.base, structure) / ot.hours_per_month) * ot.multiplier)  # same order as rules.overtime_pay
