"""Final settlement for a leaver, from the pay policy. Finance pays it; nothing here moves money.

The statement adds up what the policy offers, line by line:
- pay for the days worked in the last month (none when the person works to the month's last day: that month's payroll pays them);
- unused annual leave, at gross / 30 a day;
- separation pay: months of the policy's base (basic or gross) for how the person left (for example 2 months for a termination);
- gratuity: months of the last base per year of service (by tier; the separation type's own scale if the policy gives one), from the
  minimum years, unless the separation type is excluded;
- the provident fund: the person's own contributions, and the company's once they have served the vesting years;
- approved adjustments for the exit month or later (the person is in no run for those months); recoveries are subtracted;
- benefit plans in a mid-month exit month: the allowance for the days worked, and the month's insurance premium share (cover ran that month).
Tax on the settlement is left to Finance.

The payroll officer works it out and sends it to the HR manager (an HR manager's own goes to their reporting manager). Approval checks the
numbers again and refuses if anything changed. The assistant may estimate (read-only), never propose or approve.
"""
import calendar
import json
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.benefits import plans
from hr_agent.modules.leave import balances
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import fund, policy, rules
from hr_agent.modules.payroll.adjustments import ALL_DEDUCTIONS
from hr_agent.modules.payroll.compensation import _approver

NOTE = "Before tax. Finance calculates the tax and pays the settlement. The policy numbers are the company's and need HR/legal confirmation."


async def _employee(s: AsyncSession, code: str, *, lock: bool = False):
    e = (await s.execute(text("select id, code, full_name, join_date, exit_date from hr.employees where code=:c" + (" for update" if lock else "")),
                         {"c": (code or "").strip().upper()})).first()
    if not e:
        raise NotFound("Employee not found")
    return e


async def default_separation(s: AsyncSession, employee_id: int) -> str:
    """How the person leaves, from an approved termination (dismissal for misconduct); otherwise a resignation."""
    t = (await s.execute(text("select reason from hr.terminations where employee_id=:i and status='approved' order by id desc limit 1"), {"i": employee_id})).scalar()
    return "resignation" if t is None else "dismissal" if t == "misconduct" else "termination"


async def compute(s: AsyncSession, emp, separation_type: str | None, lwd: date | None) -> dict:
    separation_type = separation_type or await default_separation(s, emp[0])
    if separation_type not in policy.SEPARATIONS:
        raise Invalid(f"Separation type is one of: {', '.join(policy.SEPARATIONS)}.")
    lwd = lwd or emp[4]
    if lwd is None:
        raise Invalid("Give the last working day: this employee has no exit date yet.")
    if lwd < emp[3]:
        raise Invalid("The last working day is before the join date.")
    version, pol = await policy.current(s)
    gross = (await s.execute(text("select new_gross from hr.salary_history where employee_id=:i and effective_date <= :d order by effective_date desc, id desc limit 1"),
                             {"i": emp[0], "d": lwd})).scalar()
    if gross is None:
        raise NotFound("No salary record for that date")
    st = pol.salary_structure
    day = gross / rules.DAYS_IN_PAY_MONTH
    years = rules.completed_years(emp[3], lwd)
    lines: list[dict] = []

    def line(item: str, amount: int, detail: str) -> None:
        lines.append({"item": item, "amount": amount, "detail": detail})

    month_end = lwd.day == calendar.monthrange(lwd.year, lwd.month)[1]
    # a run past draft that already paid the person for the exit month (exit entered after it was prepared) pays those days: never twice
    in_exit_run = (await s.execute(text("select 1 from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id where p.employee_id=:i and r.year=:y and r.month=:m "
                                        "and r.status <> 'draft'"), {"i": emp[0], "y": lwd.year, "m": lwd.month})).first()  # a draft is worked out again without them
    worked_from = max(emp[3], date(lwd.year, lwd.month, 1))  # a person who joined this month is paid from the join date
    days = 0 if month_end or in_exit_run else min((lwd - worked_from).days + 1, rules.DAYS_IN_PAY_MONTH)
    await balances.ensure(s, emp[0], lwd.year)  # balance rows are made lazily; without this a leaver who never opened leave gets 0
    line("final_month_pay", round(day * days), f"paid in the {lwd:%B %Y} payroll" if month_end or in_exit_run else f"{days} day(s) of {lwd:%B %Y} at gross / 30")
    unused = max((await s.execute(text("select coalesce(entitled-used-pending, 0) from hr.leave_balances where employee_id=:i and leave_type='annual' and year=:y"),
                                  {"i": emp[0], "y": lwd.year})).scalar() or 0, 0)
    line("leave_encashment", round(day * unused), f"{unused:g} unused annual leave day(s)")  # compensatory days are never paid: they lapse at exit
    months = pol.separation_pay_months.get(separation_type, 0)
    if months:
        line("separation_pay", round(policy.base_amount(gross, pol.separation_pay_base, st) * months),
             f"{months:g} month(s) of {pol.separation_pay_base} for a {separation_type.replace('_', ' ')}")
    g = pol.gratuity
    if g.enabled:
        gy = rules.service_years(emp[3], lwd, g.count_part_year_over_months)
        due = gy >= g.min_service_years and separation_type not in g.not_for
        scale = g.tiers_for(separation_type)
        rate = max((t for t in scale if gy >= t.from_years), key=lambda t: t.from_years, default=None)
        line("gratuity", rules.gratuity(policy.base_amount(gross, g.base, st), gy, scale) if due else 0,
             f"{gy} year(s) of service x {round(rate.months_per_year * rules.DAYS_IN_PAY_MONTH, 2):g} days of {g.base} a year"
             + (f" ({separation_type.replace('_', ' ')} scale)" if separation_type in g.by_separation else "") if due and rate else
             f"not due: {gy} year(s) of service, below the first tier of the "
             + (f"{separation_type.replace('_', ' ')} scale" if separation_type in g.by_separation else "gratuity scale") if due else
             f"not due: {gy} year(s) of service, minimum {g.min_service_years}" if separation_type not in g.not_for else f"not paid on {separation_type}")
    own, company = await fund.balance(s, emp[0])  # contributions in handed-off runs plus the yearly returns credited
    if own or company or pol.provident_fund.enabled:
        vested = years >= pol.provident_fund.employer_share_vests_after_years
        line("provident_fund_own", own, "the person's own contributions and their returns")
        line("provident_fund_company", company if vested else 0,
             "the company's contributions and their returns" if vested else f"not vested: {years} of {pol.provident_fund.employer_share_vests_after_years} year(s)")
    for kind, amount, y, m in await s.execute(text(
            "select a.kind, a.amount, a.year, a.month from hr.payroll_adjustments a where a.employee_id=:i and a.status='approved' and (a.year, a.month) " + (">" if month_end else ">=") + " (:y, :m) "  # a month-end leaver is in the exit month's run, which pays its adjustments
            "and not exists (select 1 from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id where p.employee_id=a.employee_id and r.year=a.year and r.month=a.month) "
            "order by a.year, a.month, a.id"), {"i": emp[0], "y": lwd.year, "m": lwd.month}):
        line(kind, -amount if kind in ALL_DEDUCTIONS else amount, f"approved adjustment for {y}-{m:02d}")
    if days:  # a mid-month leaver is in no run for the exit month; a run that already paid them carries these lines (days is then 0)
        for kind, amount in (await plans.month_lines(s, lwd.year, lwd.month, [emp[0]])).get(emp[0], []):
            if kind == "benefit_allowance":
                line(kind, round(amount * days / rules.DAYS_IN_PAY_MONTH), f"{days} day(s) of the {lwd:%B %Y} benefit allowance")
            else:
                line(kind, -amount, f"{lwd:%B %Y} insurance premium, employee's share")
    return {"employee_code": emp[1], "separation_type": separation_type, "last_working_day": lwd.isoformat(), "completed_years": years, "gross": gross,
            "lines": lines, "total": sum(x["amount"] for x in lines), "policy_version": version, "rules_version": rules.RULES_VERSION, "note": NOTE}


async def estimate(ctx: HRRequestContext, code: str, separation_type: str | None = None, lwd: date | None = None) -> dict:
    """Read-only: what the settlement would be today."""
    rbac.authorize(ctx, "payroll.preview")
    async with db.session() as s, s.begin():
        out = await compute(s, await _employee(s, code), separation_type, lwd)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.settlement_estimate", target=out["employee_code"], status="ok",
                         meta={"lwd": out["last_working_day"], "type": out["separation_type"]}))
    return out


async def propose(ctx: HRRequestContext, code: str, separation_type: str | None, lwd: date | None = None) -> dict:
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s, s.begin():
        emp = await _employee(s, code, lock=True)
        if emp[0] == ctx.employee_id:
            raise NotAllowed("You cannot prepare your own settlement.")
        if (await s.execute(text("select 1 from hr.final_settlements where employee_id=:i and status in ('pending','approved')"), {"i": emp[0]})).first():
            raise Conflict("This person already has a settlement waiting or approved.")
        open_run = (await s.execute(text("select r.year, r.month, r.status from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id "
                                         "where p.employee_id=:i and r.status <> 'handed_to_finance' order by r.year, r.month limit 1"), {"i": emp[0]})).first()
        if open_run:  # its provident fund and pay are not final yet, so the settlement would miss them
            raise Conflict(f"This person is in the {open_run[0]}-{open_run[1]:02d} run, which is still {open_run[2]}. Hand it to Finance first, then prepare the settlement.")
        out = await compute(s, emp, separation_type, lwd)
        if date.fromisoformat(out["last_working_day"]) > clock.today() + timedelta(days=120):
            raise Invalid("The last working day is more than 120 days away; prepare the settlement nearer the time.")
        approver = await _approver(s, emp[0])
        separation_type = out["separation_type"]
        payload = {"employee_code": emp[1], "separation_type": separation_type, "last_working_day": out["last_working_day"], "total": out["total"],
                   "policy_version": out["policy_version"]}
        req = await approvals.create(s, type_="final_settlement", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=approver)
        sid = (await s.execute(text("insert into hr.final_settlements (employee_id, separation_type, last_working_day, lines, total, policy_version, status, approval_id, "
                                    "prepared_by_id, created_at) values (:e,:t,:d,cast(:l as jsonb),:tot,:v,'pending',:r,:b,:n) returning id"),
                               {"e": emp[0], "t": separation_type, "d": date.fromisoformat(out["last_working_day"]), "l": json.dumps(out["lines"]), "tot": out["total"],
                                "v": out["policy_version"], "r": req.id, "b": ctx.employee_id, "n": clock.now()})).scalar_one()
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.settlement_propose", target=emp[1], status="ok", meta={"approval_id": req.id}))
    return {"settlement_id": sid, "approval_id": req.id, "total": out["total"], "approver": "their reporting manager" if approver else "HR manager"}


async def listing(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s:
        rows = (await s.execute(text("select f.id, e.code, e.full_name, f.separation_type, f.last_working_day, f.total, f.status, f.lines, f.created_at, f.approved_at "
                                     "from hr.final_settlements f join hr.employees e on e.id=f.employee_id order by f.id desc limit 200"))).all()
    return [{"id": r[0], "employee_code": r[1], "employee_name": r[2], "separation_type": r[3], "last_working_day": r[4].isoformat(), "total": r[5], "status": r[6],
             "lines": r[7], "created_at": r[8].isoformat(), "approved_at": r[9].isoformat() if r[9] else None} for r in rows]


# ---- approval-engine handler: final_settlement ------------------------------------------------------------------------------------------------
async def _row(s: AsyncSession, approval_id: int):
    return (await s.execute(text("select f.id, f.employee_id, e.code, e.full_name, f.separation_type, f.last_working_day, f.total, f.lines from hr.final_settlements f "
                                 "join hr.employees e on e.id=f.employee_id where f.approval_id=:r"), {"r": approval_id})).first()


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    f = await _row(s, req.id)
    if approver_id == f[1]:
        raise NotAllowed("You cannot approve your own settlement.")
    again = await compute(s, await _employee(s, f[2], lock=True), f[4], f[5])
    if again["total"] != f[6] or again["lines"] != f[7]:
        raise Conflict("The numbers changed since the settlement was prepared (pay, leave, policy or adjustments). Reject it and prepare it again.")
    await s.execute(text("update hr.final_settlements set status='approved', approved_at=:n where id=:i"), {"n": clock.now(), "i": f[0]})
    await notifications.notify(s, req.requested_by_id, "payroll", f"Final settlement for {f[2]} approved", "Hand the statement to Finance for payment.", f"settlement:{f[0]}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await s.execute(text("update hr.final_settlements set status='rejected' where approval_id=:r and status='pending'"), {"r": req.id})
    await notifications.notify(s, req.requested_by_id, "payroll", f"Final settlement {status}", f"The settlement for {req.payload['employee_code']} was {status}.", f"approval:{req.id}")


def _by_item(lines: list[dict]) -> dict[str, int]:
    """Lines summed by item, so two adjustments of the same kind both count and the breakdown adds up to the total."""
    out: dict[str, int] = {}
    for x in lines:
        out[x["item"]] = out.get(x["item"], 0) + x["amount"]
    return out


async def _describe(s: AsyncSession, req) -> dict:
    """The HR manager sees the person and every line; the assistant sees neither the amounts nor the name."""
    f = await _row(s, req.id)
    return {"employee_code": f[2], "employee_name": f[3], "separation_type": f[4], "last_working_day": f[5].isoformat(),
            "breakdown": _by_item(f[7]), "settlement_total": f[6],
            "note": "Approving fixes the statement for Finance to pay. It does not pay anyone or end the employment."}


approvals.register("final_settlement", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
approvals.AGENT_HIDDEN |= {"breakdown", "settlement_total"}
