"""Workers' Profit Participation Fund (Labour Act chapter XV), for companies that are covered; off until the HR manager turns it on.

After a year (July to June) closes, payroll enters the year's net profit. The policy's percent of it (5% in the Act) is the contribution,
split into the participation fund (80%), the welfare fund (10%) and the government's welfare foundation fund (10%). The cash part of the
participation fund (two-thirds; the rest is invested) is shared equally among everyone who served at least the minimum months (9) in the year,
leaving out the owners, partners and directors listed in the policy. The HR manager approves; approval records each person's share and tells
them. Payment is outside payroll (Finance pays and deposits). Numbers need HR/legal confirmation against the current Act.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import policy, rules


def months_served(join: date, exit_: date | None, start: date, end: date) -> int:
    """Completed months of service inside [start, end]."""
    a, b = max(join, start), min(exit_ or end, end)
    if b < a:
        return 0
    b += timedelta(days=1)
    return (b.year - a.year) * 12 + b.month - a.month - (b.day < a.day)


def split(net_profit: int, w: policy.Wppf, members: int) -> dict:
    contribution = round(net_profit * w.percent_of_profit / 100)
    participation = round(contribution * w.participation_percent / 100)
    welfare = round(contribution * w.welfare_percent / 100)
    cash = round(participation * w.cash_percent_of_participation / 100)
    return {"contribution": contribution, "participation": participation, "welfare": welfare, "foundation": contribution - participation - welfare,
            "cash": cash, "members": members, "share": cash // members if members else 0}


def _year(fund_year: str) -> tuple[date, date]:
    try:
        months = rules.fiscal_months(fund_year)
    except ValueError as e:
        raise Invalid(str(e)) from None
    start, (ey, em) = date(*months[0], 1), months[-1]
    return start, date(ey + em // 12, em % 12 + 1, 1) - timedelta(days=1)


async def _members(s: AsyncSession, w: policy.Wppf, start: date, end: date) -> list[int]:
    rows = (await s.execute(text("select id, code, join_date, exit_date from hr.employees where status <> 'onboarding' and join_date <= :e "
                                 "and (exit_date is null or exit_date >= :s)"), {"s": start, "e": end})).all()
    return [r[0] for r in rows if r[1] not in w.excluded_codes and months_served(r[2], r[3], start, end) >= w.min_service_months]


async def propose(ctx: HRRequestContext, fund_year: str, net_profit: int) -> dict:
    rbac.authorize(ctx, "payroll.prepare")
    start, end = _year(fund_year)
    if not 0 < net_profit <= 10**13:
        raise Invalid("The net profit is a positive amount in BDT. A year with a loss has no contribution.")
    if clock.today() <= end:
        raise Invalid(f"The {fund_year} year ends on {end.isoformat()}; enter its profit after that.")
    async with db.session() as s, s.begin():
        version, pol = await policy.current(s)
        if not pol.wppf.enabled:
            raise Invalid("The pay policy does not have the Workers' Profit Participation Fund turned on.")
        await s.execute(text("lock table hr.wppf_years in exclusive mode"))
        st = (await s.execute(text("select status from hr.wppf_years where fund_year=:y"), {"y": fund_year})).scalar()
        if st in ("pending", "approved"):
            raise Conflict(f"The {fund_year} fund is already {st}.")
        await s.execute(text("delete from hr.wppf_years where fund_year=:y and status='rejected'"), {"y": fund_year})  # a rejected one may be entered again
        members = await _members(s, pol.wppf, start, end)
        f = split(net_profit, pol.wppf, len(members))
        req = await approvals.create(s, type_="profit_participation_fund", payload={"fund_year": fund_year, "net_profit": net_profit, "policy_version": version, **f},
                                     requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        wid = (await s.execute(text(
            "insert into hr.wppf_years (fund_year, net_profit, contribution, participation, welfare, foundation, cash, members, share, policy_version, status, approval_id, "
            "proposed_by_id, created_at) values (:y,:p,:contribution,:participation,:welfare,:foundation,:cash,:members,:share,:v,'pending',:a,:b,:n) returning id"),
            {"y": fund_year, "p": net_profit, "v": version, "a": req.id, "b": ctx.employee_id, "n": clock.now(), **f})).scalar_one()
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.wppf_propose", target=f"wppf:{fund_year}", status="ok",
                         meta={"approval_id": req.id, "net_profit": net_profit, "members": f["members"]}))
    return {"id": wid, "approval_id": req.id, "status": "pending", "fund_year": fund_year, "net_profit": net_profit, **f}


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    row = (await s.execute(text("select id, status from hr.wppf_years where approval_id=:a for update"), {"a": req.id})).first()
    if not row or row[1] != "pending":
        raise Conflict("This fund is no longer waiting for approval.")
    w = (await policy.at_version(s, p["policy_version"])).wppf
    start, end = _year(p["fund_year"])
    members = await _members(s, w, start, end)
    if len(members) != p["members"]:
        raise Conflict("Who qualifies has changed since this was entered; enter the year again.")
    await s.execute(text("insert into hr.wppf_shares (wppf_id, employee_id, amount) values (:w,:e,:a)"), [{"w": row[0], "e": e, "a": p["share"]} for e in members])
    await s.execute(text("update hr.wppf_years set status='approved' where id=:i"), {"i": row[0]})
    await notifications.notify_many(s, members, "payroll", "Profit participation share",
                                    f"Your Workers' Profit Participation Fund share for {p['fund_year']} is {p['share']:,} BDT. Finance pays it.", f"wppf:{p['fund_year']}")
    await notifications.notify(s, req.requested_by_id, "payroll", "Profit participation fund approved", f"The {p['fund_year']} fund was approved.", None)


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await s.execute(text("update hr.wppf_years set status='rejected' where approval_id=:a and status='pending'"), {"a": req.id})
    await notifications.notify(s, req.requested_by_id, "payroll", f"Profit participation fund {status}", f"The {req.payload['fund_year']} fund was {status}.", None)


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    return {"fund_year": p["fund_year"], "net_profit": p["net_profit"], "contribution": p["contribution"], "participation_fund": p["participation"],
            "welfare_fund": p["welfare"], "welfare_foundation_fund": p["foundation"], "paid_in_cash_now": p["cash"], "people": p["members"], "share_each": p["share"],
            "note": "Approving records each person's share and tells them. Finance pays the shares and deposits the funds; nothing is paid here."}


async def listing(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s:
        rows = (await s.execute(text("select w.id, w.fund_year, w.net_profit, w.contribution, w.participation, w.welfare, w.foundation, w.cash, w.members, w.share, w.status, "
                                     "e.full_name, w.created_at from hr.wppf_years w join hr.employees e on e.id=w.proposed_by_id order by w.fund_year desc"))).all()
    keys = ("id", "fund_year", "net_profit", "contribution", "participation", "welfare", "foundation", "cash", "members", "share", "status", "proposed_by")
    return [{**dict(zip(keys, r[:12])), "created_at": r[12].isoformat()} for r in rows]


async def shares(ctx: HRRequestContext, wppf_id: int) -> list[dict]:
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s:
        if not (await s.execute(text("select 1 from hr.wppf_years where id=:i"), {"i": wppf_id})).first():
            raise NotFound("Not found")
        rows = (await s.execute(text("select e.code, e.full_name, x.amount from hr.wppf_shares x join hr.employees e on e.id=x.employee_id where x.wppf_id=:i order by e.code"),
                                {"i": wppf_id})).all()
    return [{"employee_code": r[0], "employee_name": r[1], "amount": r[2]} for r in rows]


approvals.register("profit_participation_fund", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
