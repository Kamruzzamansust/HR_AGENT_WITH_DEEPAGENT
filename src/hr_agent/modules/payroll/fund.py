"""Provident fund balances and the fund's yearly return.

A member's balance is their contributions in handed-off runs (their own share and the company's) plus the returns credited so far. The company
invests the fund; where the money is invested is not the employee's concern and is not recorded here. Once an income year (July to June) is over,
the HR manager or the payroll officer enters the fund's return for it as a percent, once. Every member still in service at the year end is
credited that percent of their own and of their company balance at that date (the company part is paid out only once vested, see settlement).
"""
import calendar
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import rules


async def balance(s: AsyncSession, employee_id: int) -> tuple[int, int]:
    """(own, company): contributions in handed-off runs plus credited returns."""
    own, company = (await s.execute(text(
        "select coalesce(sum(p.pf_employee),0), coalesce(sum(p.pf_employer),0) from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id "
        "where p.employee_id=:i and r.status='handed_to_finance'"), {"i": employee_id})).one()
    r_own, r_company = (await s.execute(text("select coalesce(sum(own),0), coalesce(sum(company),0) from hr.pf_credits where employee_id=:i"), {"i": employee_id})).one()
    return own + r_own, company + r_company


async def credit_year(ctx: HRRequestContext, fund_year: str, rate: float) -> dict:
    rbac.authorize(ctx, "payroll.fund")
    try:
        months = rules.fiscal_months(fund_year)
    except ValueError as e:
        raise Invalid(str(e)) from None
    if not 0 < rate <= 30:
        raise Invalid("The return is a percent above 0 and at most 30.")
    end_y, end_m = months[-1]
    end = date(end_y, end_m, calendar.monthrange(end_y, end_m)[1])
    if clock.today() <= end:
        raise Invalid(f"The {fund_year} year ends on {end.isoformat()}; credit its return after that.")
    async with db.session() as s, s.begin():
        await s.execute(text("lock table hr.pf_returns in exclusive mode"))
        if (await s.execute(text("select 1 from hr.pf_returns where fund_year=:y"), {"y": fund_year})).first():
            raise Conflict(f"The {fund_year} return has already been credited.")
        # balances at the year end, for people still employed then
        rows = (await s.execute(text(
            "with c as (select p.employee_id, sum(p.pf_employee) own, sum(p.pf_employer) company from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id "
            "           where r.status='handed_to_finance' and (r.year, r.month) <= (:y, :m) group by 1), "
            "     k as (select c.employee_id, sum(c.own) own, sum(c.company) company from hr.pf_credits c join hr.pf_returns f on f.id=c.return_id group by 1) "
            "select e.id, coalesce(c.own,0) + coalesce(k.own,0), coalesce(c.company,0) + coalesce(k.company,0) from hr.employees e "
            "left join c on c.employee_id=e.id left join k on k.employee_id=e.id where (e.exit_date is null or e.exit_date > :end) "
            "and coalesce(c.own,0) + coalesce(k.own,0) + coalesce(c.company,0) + coalesce(k.company,0) > 0"), {"y": end_y, "m": end_m, "end": end})).all()
        credits = [(eid, rules.percent_of(own, rate), rules.percent_of(company, rate)) for eid, own, company in rows]
        total = sum(a + b for _, a, b in credits)
        rid = (await s.execute(text("insert into hr.pf_returns (fund_year, rate, members, total, credited_by_id, created_at) values (:y,:r,:n,:t,:b,:now) returning id"),
                               {"y": fund_year, "r": rate, "n": len(credits), "t": total, "b": ctx.employee_id, "now": clock.now()})).scalar_one()
        if credits:
            await s.execute(text("insert into hr.pf_credits (return_id, employee_id, own, company) values (:r,:e,:o,:c)"),
                            [{"r": rid, "e": eid, "o": a, "c": b} for eid, a, b in credits])
            await notifications.notify_many(s, [eid for eid, _, _ in credits], "payroll", "Provident fund return",
                                            f"Your provident fund was credited with its {fund_year} return of {rate:g}%.", f"pf:{fund_year}")
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.pf_return", target=f"pf:{fund_year}", status="ok",
                         meta={"rate": rate, "members": len(credits), "total": total}))
    return {"fund_year": fund_year, "rate": rate, "members": len(credits), "total": total}


async def returns(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "payroll.fund")
    async with db.session() as s:
        rows = (await s.execute(text("select f.fund_year, f.rate, f.members, f.total, e.full_name, f.created_at from hr.pf_returns f join hr.employees e on e.id=f.credited_by_id "
                                     "order by f.fund_year desc"))).all()
    return [{"fund_year": r[0], "rate": r[1], "members": r[2], "total": r[3], "credited_by": r[4], "credited_at": r[5].isoformat()} for r in rows]
