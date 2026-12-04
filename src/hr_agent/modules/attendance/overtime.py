"""Overtime approval (S1). When the pay policy says overtime needs approval, only approved days are paid. A line manager approves their
direct reports' overtime for a month; HR (`roster.manage`) can approve anyone's. Nobody approves their own, and a month whose payroll is
handed to Finance cannot change. The list shows what payroll will pay (`payroll/overtime.py`), so the approver sees caps and eligibility.
"""
from datetime import date, timedelta

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.core.errors import Invalid, NotAllowed
from hr_agent.modules.attendance.rosters import scope
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import locks, policy
from hr_agent.modules.payroll import overtime as pay_overtime


def _month(month: str) -> tuple[date, date]:
    try:
        first = date.fromisoformat(f"{month}-01")
    except ValueError:
        raise Invalid("The month is YYYY-MM.") from None
    return first, (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


async def team(ctx: HRRequestContext, month: str) -> dict:
    first, last = _month(month)
    async with db.session() as s:
        people = await scope(s, ctx, None)
        _, pol = await policy.current(s)
        mins = await pay_overtime.counted(s, pol.overtime, [p[0] for p in people], first, last)
        closed = await locks.is_closed(s, first)
    rows = [{"employee_code": code, "employee_name": name, **mins[eid], "waiting": mins[eid]["recorded"] - mins[eid]["approved"]}
            for eid, code, name in people if mins[eid]["recorded"]]
    o = pol.overtime
    rule = ("Overtime is not paid (the pay policy has it off)." if not o.enabled else
            f"Paid at {o.multiplier:g} x hourly {o.base} for designation level {o.max_level} and below; at most "
            f"{o.daily_cap_minutes or 'any'} minutes a day and {o.weekly_cap_minutes or 'any'} a week"
            + ("; only approved overtime is paid." if o.requires_approval else "; no approval needed."))
    return {"month": month, "closed": closed, "requires_approval": o.enabled and o.requires_approval, "rule": rule, "people": rows}


async def approve(ctx: HRRequestContext, employee_code: str, month: str) -> dict:
    first, last = _month(month)
    code = employee_code.strip().upper()
    async with db.session() as s, s.begin():
        allowed = {c: e for e, c, _ in await scope(s, ctx, None)}
        if code not in allowed:
            raise NotAllowed(f"You cannot approve the overtime of {code}.")
        eid = allowed[code]
        if eid == ctx.employee_id:
            raise NotAllowed("You cannot approve your own overtime.")
        await locks.ensure_open(s, first, last, what="This overtime")
        rows = (await s.execute(text("update hr.attendance_records set overtime_approved_by_id=:a, overtime_approved_at=:n where employee_id=:e "
                                     "and work_date between :f and :l and overtime_minutes > 0 and overtime_approved_by_id is null and not exists (select 1 from hr.leave_credits c "
                                     "where c.employee_id=hr.attendance_records.employee_id and c.work_date=hr.attendance_records.work_date "
                                     "and c.kind='worked_day' and c.status='approved') returning overtime_minutes"),
                                {"a": ctx.employee_id, "n": clock.now(), "e": eid, "f": first, "l": last})).scalars().all()
        if rows:
            await notifications.notify(s, eid, "attendance", "Overtime approved", f"Your overtime for {month} ({sum(rows)} minutes) was approved.", None)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="attendance.overtime_approve", target=f"{code}:{month}", status="ok",
                         meta={"days": len(rows), "minutes": sum(rows)}))
    return {"employee_code": code, "month": month, "days": len(rows), "minutes": sum(rows)}
