"""Yearly leave encashment (S1), when the pay policy turns it on.

After a leave year (January to December) ends, payroll works out each current employee's unused days of the policy's leave type that
do NOT carry forward (unused minus the leave policy's carry-forward maximum), up to `max_days`, at the base (basic or gross, from the salary
on 31 December) divided by `days_per_month`. Those days would otherwise be lost, so balances do not change. Payroll sends the lines as one
`leave_encashment` adjustment, which the HR manager always approves, to be paid in a draft month. People who have left are paid through
their final settlement instead. HR managers are listed apart (their pay goes to their own manager); the officer's own line too: another
payroll officer sends those from Adjustments (kind leave encashment, the same note). People already sent for the year are skipped, so
lines sent separately never block the rest.
"""
from datetime import date

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid
from hr_agent.modules.leave import balances
from hr_agent.modules.payroll import adjustments, policy


def note_for(year: int) -> str:
    return f"Leave encashment {year}"


async def calculate(ctx: HRRequestContext, year: int) -> dict:
    rbac.authorize(ctx, "payroll.prepare")
    if clock.today() <= date(year, 12, 31):
        raise Invalid(f"The {year} leave year ends on {year}-12-31; work out encashment after that.")
    async with db.session() as s, s.begin():
        _, pol = await policy.current(s)
        le = pol.leave_encashment
        if not le.enabled:
            raise Invalid("The pay policy does not offer leave encashment. The HR manager can turn it on in the pay policy.")
        cf_max = (await s.execute(text("select carry_forward_max from hr.leave_policies where leave_type=:t"), {"t": le.leave_type})).scalar()
        if cf_max is None:
            raise Invalid(f"There is no '{le.leave_type}' leave policy.")
        people = (await s.execute(text("select id from hr.employees where status in ('active','probation') and exit_date is null and join_date <= :e"),
                                  {"e": date(year, 12, 31)})).scalars().all()
        for eid in people:  # rows a person never opened that year: made now, as balance screens would, with that year's carry-forward
            await balances.ensure(s, eid, year)
        rows = (await s.execute(text(
            "select e.id, e.code, e.full_name, b.entitled - b.used - b.pending, (select h.new_gross from hr.salary_history h where h.employee_id=e.id "
            "and h.effective_date <= :e order by h.effective_date desc, h.id desc limit 1) from hr.leave_balances b join hr.employees e on e.id=b.employee_id "
            "where b.year=:y and b.leave_type=:t and e.id = any(:ids) order by e.code"), {"y": year, "t": le.leave_type, "e": date(year, 12, 31), "ids": list(people)})).all()
        hr_managers = set((await s.execute(text("select employee_id from hr.users where role='hr_manager'"))).scalars())
        done = set((await s.execute(text("select employee_id from hr.payroll_adjustments where kind='leave_encashment' and note=:n "
                                         "and status in ('pending','approved')"), {"n": note_for(year)})).scalars())
    lines, separate = [], []
    for eid, code, name, unused, gross in rows:
        days = min(max(unused - cf_max, 0), le.max_days)
        if not days or not gross or eid in done:
            continue
        amount = round(policy.base_amount(gross, le.base, pol.salary_structure) / le.days_per_month * days)
        line = {"employee_code": code, "employee_name": name, "days": days, "amount": amount,
                "detail": f"{unused:g} unused, {min(unused, cf_max):g} carried forward, {days:g} paid at {le.base} / {le.days_per_month}"}
        (separate if eid in hr_managers or eid == ctx.employee_id else lines).append(line)
    return {"year": year, "leave_type": le.leave_type, "carry_forward_max": cf_max, "max_days": le.max_days, "people": len(lines),
            "total": sum(x["amount"] for x in lines), "already_sent": len(done), "lines": lines, "separate": separate,
            "note": "Days above what carries forward would be lost, so paying them does not change balances. The HR manager approves the request."}


async def send(ctx: HRRequestContext, year: int, pay_year: int, pay_month: int) -> dict:
    """Send the calculated lines as one adjustment for a draft month (HR manager approval)."""
    calc = await calculate(ctx, year)
    if not calc["lines"]:
        raise (Conflict(f"Leave encashment for {year} was already sent for everyone with days to encash.") if calc["already_sent"]
               else Invalid(f"Nobody has {year} leave to encash."))
    return await adjustments.propose(ctx, pay_year, pay_month, "leave_encashment", note_for(year), [(x["employee_code"], x["amount"]) for x in calc["lines"]])
