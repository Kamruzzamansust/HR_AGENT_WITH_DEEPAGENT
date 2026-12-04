"""Provident fund balances and the fund's yearly return.

A member's balance is their contributions in handed-off runs (their own share and the company's) plus the returns credited so far. The company
invests the fund; where the money is invested is not the employee's concern and is not recorded here. Once an income year (July to June) is over,
the payroll officer (or an HR manager) enters the fund's return for it as a percent and another HR manager approves it, once, after every run of
the year is handed to Finance. Every member still in service on the year's last day is credited that percent of their own and of their company
balance at that date (the company part is paid out only once vested, see settlement). Earlier years' returns compound; later ones do not.
"""
import calendar
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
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


def _year(fund_year: str) -> tuple[list[tuple[int, int]], date]:
    try:
        months = rules.fiscal_months(fund_year)
    except ValueError as e:
        raise Invalid(str(e)) from None
    end_y, end_m = months[-1]
    return months, date(end_y, end_m, calendar.monthrange(end_y, end_m)[1])


async def _ready(s: AsyncSession, fund_year: str, months: list[tuple[int, int]]) -> None:
    """Refuses while the year cannot be credited correctly: already credited, or its payroll not final."""
    if (await s.execute(text("select 1 from hr.pf_returns where fund_year=:y"), {"y": fund_year})).first():
        raise Conflict(f"The {fund_year} return has already been credited.")
    runs = {(y, m): st for y, m, st in await s.execute(text("select year, month, status from hr.payroll_runs where (year, month) >= (:fy, :fm) and (year, month) <= (:ey, :em)"),
                                                        {"fy": months[0][0], "fm": months[0][1], "ey": months[-1][0], "em": months[-1][1]})}
    open_ = sorted(k for k, st in runs.items() if st != "handed_to_finance")
    if open_:
        raise Conflict(f"The {open_[0][0]}-{open_[0][1]:02d} run is not handed to Finance yet; credit the return once the year's payroll is final.")
    if runs and months[-1] not in runs:
        raise Conflict(f"The {months[-1][0]}-{months[-1][1]:02d} run has not been made yet; credit the return once the year's payroll is final.")


async def _credits(s: AsyncSession, fund_year: str, months: list[tuple[int, int]], end: date, rate: float) -> list[tuple[int, int, int]]:
    """(employee id, own credit, company credit) on balances at the year end, for members still employed on its last day."""
    end_y, end_m = months[-1]
    rows = (await s.execute(text(
        "with c as (select p.employee_id, sum(p.pf_employee) own, sum(p.pf_employer) company from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id "
        "           where r.status='handed_to_finance' and (r.year, r.month) <= (:y, :m) group by 1), "
        "     k as (select c.employee_id, sum(c.own) own, sum(c.company) company from hr.pf_credits c join hr.pf_returns f on f.id=c.return_id "
        "           where f.fund_year < :fy group by 1) "  # only earlier years' returns compound into this one
        "select e.id, coalesce(c.own,0) + coalesce(k.own,0), coalesce(c.company,0) + coalesce(k.company,0) from hr.employees e "
        "left join c on c.employee_id=e.id left join k on k.employee_id=e.id where (e.exit_date is null or e.exit_date >= :end) "
        "and coalesce(c.own,0) + coalesce(k.own,0) + coalesce(c.company,0) + coalesce(k.company,0) > 0"), {"y": end_y, "m": end_m, "end": end, "fy": fund_year})).all()
    return [(eid, rules.percent_of(own, rate), rules.percent_of(company, rate)) for eid, own, company in rows]


async def propose_return(ctx: HRRequestContext, fund_year: str, rate: float) -> dict:
    """The payroll officer (or an HR manager) enters the year's return; another HR manager approves it, and only then is it credited."""
    rbac.authorize(ctx, "payroll.fund")
    months, end = _year(fund_year)
    if not 0 < rate <= 30:
        raise Invalid("The return is a percent above 0 and at most 30.")
    if clock.today() <= end:
        raise Invalid(f"The {fund_year} year ends on {end.isoformat()}; credit its return after that.")
    async with db.session() as s, s.begin():
        await s.execute(text("lock table hr.pf_returns in exclusive mode"))
        await _ready(s, fund_year, months)
        if (await s.execute(text("select 1 from approval.requests where type='provident_fund_return' and status='pending' and payload->>'fund_year'=:y"), {"y": fund_year})).first():
            raise Conflict(f"A {fund_year} return is already waiting for approval.")
        credits = await _credits(s, fund_year, months, end, rate)
        req = await approvals.create(s, type_="provident_fund_return", payload={"fund_year": fund_year, "rate": rate}, requested_by_id=ctx.employee_id,
                                     required_role="hr_manager", approver_id=None)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.pf_return_propose", target=f"pf:{fund_year}", status="ok",
                         meta={"rate": rate, "approval_id": req.id}))
    return {"fund_year": fund_year, "rate": rate, "members": len(credits), "total": sum(a + b for _, a, b in credits), "status": "pending", "approval_id": req.id}


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    fund_year, rate = req.payload["fund_year"], req.payload["rate"]
    months, end = _year(fund_year)
    await s.execute(text("lock table hr.pf_returns in exclusive mode"))
    await _ready(s, fund_year, months)  # checked again: a run may have been reopened since
    credits = await _credits(s, fund_year, months, end, rate)
    total = sum(a + b for _, a, b in credits)
    rid = (await s.execute(text("insert into hr.pf_returns (fund_year, rate, members, total, credited_by_id, created_at) values (:y,:r,:n,:t,:b,:now) returning id"),
                           {"y": fund_year, "r": rate, "n": len(credits), "t": total, "b": req.requested_by_id, "now": clock.now()})).scalar_one()
    if credits:
        await s.execute(text("insert into hr.pf_credits (return_id, employee_id, own, company) values (:r,:e,:o,:c)"),
                        [{"r": rid, "e": eid, "o": a, "c": b} for eid, a, b in credits])
        await notifications.notify_many(s, [eid for eid, _, _ in credits], "payroll", "Provident fund return",
                                        f"Your provident fund was credited with its {fund_year} return of {rate:g}%.", f"pf:{fund_year}")
    await notifications.notify(s, req.requested_by_id, "payroll", "Provident fund return approved",
                               f"The {fund_year} return of {rate:g}% was credited to {len(credits)} member(s).", f"pf:{fund_year}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await notifications.notify(s, req.requested_by_id, "payroll", f"Provident fund return {status}",
                               f"The {req.payload['fund_year']} return of {req.payload['rate']:g}% was {status}; nothing was credited.", None)


async def _describe(s: AsyncSession, req) -> dict:
    fund_year, rate = req.payload["fund_year"], req.payload["rate"]
    months, end = _year(fund_year)
    credits = await _credits(s, fund_year, months, end, rate)
    return {"fund_year": fund_year, "rate_percent": rate, "members": len(credits), "credit_total": sum(a + b for _, a, b in credits),
            "note": "Approving credits this percent of every member's own and company balance at the year end. It is done once for the year and cannot be undone here."}


async def returns(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "payroll.fund")
    async with db.session() as s:
        rows = (await s.execute(text("select f.fund_year, f.rate, f.members, f.total, e.full_name, f.created_at from hr.pf_returns f join hr.employees e on e.id=f.credited_by_id "
                                     "order by f.fund_year desc"))).all()
        pending = (await s.execute(text("select r.payload->>'fund_year', (r.payload->>'rate')::float, e.full_name from approval.requests r join hr.employees e on e.id=r.requested_by_id "
                                        "where r.type='provident_fund_return' and r.status='pending' order by 1 desc"))).all()
    return ([{"fund_year": y, "rate": rt, "members": 0, "total": 0, "credited_by": who, "credited_at": None, "status": "pending"} for y, rt, who in pending]
            + [{"fund_year": r[0], "rate": r[1], "members": r[2], "total": r[3], "credited_by": r[4], "credited_at": r[5].isoformat(), "status": "credited"} for r in rows])


approvals.register("provident_fund_return", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
