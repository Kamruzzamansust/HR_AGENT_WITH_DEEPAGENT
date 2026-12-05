"""One-off payroll adjustments: a bonus, an arrear or a recovery for one person and month. People only: the assistant has no tool here.

Maker-checker: the payroll officer asks (one kind, one month, one or many people, for example a profit bonus for everyone). A request where
every line is at or below the policy's `adjustment_approval_above` counts at once; otherwise the HR manager approves the whole request
(an HR manager's own adjustment goes alone to their reporting manager). Nobody asks for an adjustment to their own pay.
`bonus_lines` works out festival, performance and profit bonuses from the pay policy (months of basic or gross); the officer reviews and sends them. Approved lines count in that month's run
the next time the draft is recalculated; until then validation reports the difference. A month whose run is past draft takes no adjustments.
A person who leaves before the month ends is not in that run, so their approved lines are paid in the final settlement instead.
Performance and profit bonuses can be asked for only when the pay policy offers them.
"""
import calendar
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import policy, rules
from hr_agent.modules.payroll.compensation import _approver

EARNINGS = ("festival_bonus", "performance_bonus", "profit_bonus", "leave_encashment", "arrear", "other_earning")
DEDUCTIONS = ("recovery",)
KINDS = EARNINGS + DEDUCTIONS  # what the payroll officer may ask for
# written only by their own approved workflows (claims, loans), never asked for here; not taxable income
SYSTEM_EARNINGS = rules.NON_TAXABLE
SYSTEM_DEDUCTIONS = ("loan_recovery",)
# worked out each month from benefit enrolments (`benefits/plans.py`), never stored as adjustments: premium share deducted, allowance paid (taxable)
BENEFIT_DEDUCTIONS = ("benefit_premium",)
ALL_DEDUCTIONS = DEDUCTIONS + SYSTEM_DEDUCTIONS + BENEFIT_DEDUCTIONS
NON_TAXABLE = SYSTEM_EARNINGS
GATED = ("festival_bonus", "performance_bonus", "profit_bonus", "leave_encashment")  # only when the pay policy offers them
ALWAYS_APPROVED_BY_HR = ("leave_encashment",)  # the HR manager decides these whatever the amount
MAX_LINES = 500
MAX_AMOUNT = 10_000_000


async def _run_status(s: AsyncSession, year: int, month: int) -> str | None:
    # locked so a validate in another session waits for this transaction instead of racing it
    return (await s.execute(text("select status from hr.payroll_runs where year=:y and month=:m for update"), {"y": year, "m": month})).scalar()


async def next_open_month(s: AsyncSession) -> tuple[int, int]:
    """The first month from this one whose run is not started or still a draft: where an approved claim or loan is paid."""
    y, m = clock.today().year, clock.today().month
    for _ in range(24):
        if await _run_status(s, y, m) in (None, "draft"):
            return y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    raise Conflict("No open payroll month in the next two years.")


async def approved_for(s: AsyncSession, year: int, month: int, employee_ids: list[int]) -> dict[int, list[tuple[str, int]]]:
    out: dict[int, list[tuple[str, int]]] = {}
    for eid, kind, amount in await s.execute(text("select employee_id, kind, amount from hr.payroll_adjustments where year=:y and month=:m and status='approved' "
                                                  "and employee_id = any(:ids) order by id"), {"y": year, "m": month, "ids": employee_ids}):
        out.setdefault(eid, []).append((kind, amount))
    return out


async def propose(ctx: HRRequestContext, year: int, month: int, kind: str, note: str, lines: list[tuple[str, int]]) -> dict:
    rbac.authorize(ctx, "payroll.prepare")
    note = (note or "").strip()
    if kind not in KINDS:
        raise Invalid(f"Kind is one of: {', '.join(KINDS)}.")
    if not 2000 <= year <= 2100 or not 1 <= month <= 12:
        raise Invalid("Give a valid year and month (1 to 12).")
    if not 3 <= len(note) <= 200:
        raise Invalid("Say what the adjustment is for (3 to 200 characters).")
    if not 1 <= len(lines) <= MAX_LINES or any(not 1 <= a <= MAX_AMOUNT for _, a in lines):
        raise Invalid(f"Give 1 to {MAX_LINES} people, each with an amount from 1 to {MAX_AMOUNT:,} BDT.")
    codes = [c.strip().upper() for c, _ in lines]
    if len(set(codes)) != len(codes):
        raise Invalid("Each person appears once in a request.")
    async with db.session() as s, s.begin():
        _, pol = await policy.current(s)
        if kind in GATED and not getattr(pol, kind).enabled:
            raise Invalid(f"The pay policy does not offer a {kind.replace('_', ' ')}. The HR manager can turn it on in the pay policy.")
        status = await _run_status(s, year, month)
        if status not in (None, "draft"):
            raise Conflict(f"The {year}-{month:02d} run is '{status}'. Choose the next month, or reopen the run first.")
        first = date(year, month, 1)
        last = date(year, month, calendar.monthrange(year, month)[1])
        rows = {r[0]: r[1] for r in await s.execute(text("select code, id from hr.employees where code = any(:c) and status <> 'onboarding' "
                                                         "and join_date <= :l and (exit_date is null or exit_date >= :f)"), {"c": codes, "f": first, "l": last})}
        missing = [c for c in codes if c not in rows]
        if missing:
            raise Invalid(f"Not employed in {year}-{month:02d}: {', '.join(missing[:10])}.")
        if ctx.employee_id in rows.values():
            raise NotAllowed("You cannot ask for an adjustment to your own pay.")
        amounts = [{"code": c, "amount": a} for (_, a), c in zip(lines, codes)]
        payload = {"year": year, "month": month, "kind": kind, "note": note, "lines": amounts, "total": sum(a for _, a in lines)}
        # the limit is per person per month across requests, so splitting an amount does not avoid approval
        before = dict((await s.execute(text("select employee_id, sum(amount) from hr.payroll_adjustments where year=:y and month=:m and status in ('pending','approved') "
                                            "and employee_id = any(:ids) group by 1"), {"y": year, "m": month, "ids": list(rows.values())})).all())
        approvers = {eid: await _approver(s, eid) for eid in rows.values()}
        if any(approvers.values()) and len(rows) > 1:
            raise Invalid("Put an HR manager's adjustment in a request of its own: it goes to their reporting manager.")
        needs_approval = (pol.adjustment_approval_above == 0 or kind in ALWAYS_APPROVED_BY_HR or any(approvers.values())  # an HR manager's pay change is always decided by another person
                          or any(before.get(rows[c], 0) + a > pol.adjustment_approval_above for (_, a), c in zip(lines, codes)))
        req, approver = None, None
        if needs_approval:
            approver = next((a for a in approvers.values() if a is not None), None)
            req = await approvals.create(s, type_="payroll_adjustment", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=approver)
        now = clock.now()
        await s.execute(text("insert into hr.payroll_adjustments (employee_id, year, month, kind, amount, note, status, approval_id, created_by_id, created_at) "
                             "values (:e,:y,:m,:k,:a,:n,:st,:r,:b,:t)"),
                        [{"e": rows[x["code"]], "y": year, "m": month, "k": kind, "a": x["amount"], "n": note, "st": "pending" if req else "approved",
                          "r": req.id if req else None, "b": ctx.employee_id, "t": now} for x in amounts])
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.adjustment_propose", target=f"{year}-{month:02d}",
                         status="ok", meta={"approval_id": req.id if req else None, "kind": kind, "people": len(amounts), "total": payload["total"],
                                            "approval_limit": pol.adjustment_approval_above}))
    return {"approval_id": req.id if req else None, "status": "pending" if req else "approved", "people": len(amounts), "total": payload["total"],
            "approver": None if not req else "their reporting manager" if approver else "HR manager"}


async def listing(ctx: HRRequestContext, year: int, month: int) -> list[dict]:
    rbac.authorize(ctx, "payroll.prepare")
    async with db.session() as s:
        rows = (await s.execute(text("select a.id, e.code, e.full_name, a.kind, a.amount, a.note, a.status, a.approval_id from hr.payroll_adjustments a "
                                     "join hr.employees e on e.id=a.employee_id where a.year=:y and a.month=:m order by a.id desc"), {"y": year, "m": month})).all()
    return [{"id": r[0], "employee_code": r[1], "employee_name": r[2], "kind": r[3], "amount": r[4], "deduction": r[3] in ALL_DEDUCTIONS, "note": r[5],
             "status": r[6], "approval_id": r[7]} for r in rows]


async def bonus_lines(ctx: HRRequestContext, year: int, month: int, kind: str, pool: int | None = None) -> dict:
    """Read-only: each eligible person's bonus for the month under the pay policy, for the payroll officer to check and send as one request.
    Festival: months of the base, after the minimum service. Performance: months of the base by the person's latest final review rating.
    Profit: months of the base, or an equal share of `pool`. Base = basic or gross of the month's salary, under the company's salary structure."""
    rbac.authorize(ctx, "payroll.prepare")
    if kind not in GATED:
        raise Invalid("Bonus is festival_bonus, performance_bonus or profit_bonus.")
    first = date(year, month, 1)
    last = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    async with db.session() as s:
        _, pol = await policy.current(s)
        rule = getattr(pol, kind)
        if not rule.enabled:
            raise Invalid(f"The pay policy does not offer a {kind.replace('_', ' ')}.")
        emps = (await s.execute(text(
            "select e.id, e.code, e.full_name, e.join_date, (select new_gross from hr.salary_history h where h.employee_id=e.id and h.effective_date <= :l "
            "order by h.effective_date desc, h.id desc limit 1) from hr.employees e where e.status in ('active','probation') and e.join_date <= :f "
            "and (e.exit_date is null or e.exit_date >= :l) order by e.code"), {"f": first, "l": last})).all()
        hr_managers = set((await s.execute(text("select employee_id from hr.users where role='hr_manager'"))).scalars())
        ratings = {}
        if kind == "performance_bonus":
            ratings = dict((await s.execute(text(
                "select distinct on (f.employee_id) f.employee_id, f.final_rating from hr.review_forms f join hr.review_cycles c on c.id=f.cycle_id "
                "where f.final_rating is not null and c.status='closed' order by f.employee_id, c.period_end desc"))).all())
    st, out = pol.salary_structure, []
    eligible = [e for e in emps if e[4]]  # the officer is counted (a pool is shared by everyone), then left out of the list below
    if kind == "profit_bonus" and rule.method == "equal_share_of_pool":
        if not pool or pool <= 0:
            raise Invalid("Give the profit pool to share.")
        eligible = [e for e in eligible if _service_months(e[3], last) >= rule.min_service_months]
        share = pool // len(eligible) if eligible else 0
        out = [{"employee_code": e[1], "employee_name": e[2], "amount": share, "detail": f"equal share of {pool:,} among {len(eligible)}"} for e in eligible]
    else:
        for eid, code, name, join, gross in eligible:
            if kind == "performance_bonus":
                rating = ratings.get(eid)
                months = rule.months_by_rating.get(str(rating), 0) if rating else 0
                detail = f"rating {rating}: {months:g} month(s) of {rule.base}" if rating else "no final rating"
            else:
                if _service_months(join, last) < rule.min_service_months:
                    continue
                months, detail = rule.months, f"{rule.months:g} month(s) of {rule.base}"
            amount = round(policy.base_amount(gross, rule.base, st) * months)
            if amount > 0:
                out.append({"employee_code": code, "employee_name": name, "amount": amount, "detail": detail})
    ids = {e[1]: e[0] for e in eligible}
    own = [x for x in out if ids[x["employee_code"]] == ctx.employee_id]  # nobody asks for an adjustment to their own pay
    separate = [x for x in out if ids[x["employee_code"]] in hr_managers and ids[x["employee_code"]] != ctx.employee_id]  # their pay change goes to their own manager
    out = [x for x in out if ids[x["employee_code"]] not in hr_managers and ids[x["employee_code"]] != ctx.employee_id]
    return {"kind": kind, "year": year, "month": month, "people": len(out), "total": sum(x["amount"] for x in out), "lines": out, "separate": separate,
            "approval_limit": pol.adjustment_approval_above,
            "note": "Check the list, then send it as one adjustment request."
                    + (f" Your own share ({own[0]['amount']:,} BDT) is left out: another payroll person or HR asks for it." if own else "")
                    + (" HR managers are listed apart: send each one's as a request of its own." if separate else "")}


def _service_months(join: date, on: date) -> int:
    return (on.year - join.year) * 12 + on.month - join.month - (on.day < join.day)


# ---- approval-engine handler: payroll_adjustment ------------------------------------------------------------------------------------------------
async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    status = await _run_status(s, p["year"], p["month"])
    if status not in (None, "draft"):
        raise Conflict(f"The {p['year']}-{p['month']:02d} run is '{status}' now; nothing was approved. Reject this and ask for the next month.")
    if (await s.execute(text("select 1 from hr.payroll_adjustments where approval_id=:r and employee_id=:a"), {"r": req.id, "a": approver_id})).first():
        raise NotAllowed("You are in this request; someone else approves it.")
    await s.execute(text("update hr.payroll_adjustments set status='approved' where approval_id=:r and status='pending'"), {"r": req.id})
    await notifications.notify(s, req.requested_by_id, "payroll", "Payroll adjustment approved",
                               f"Approved for {p['year']}-{p['month']:02d}. Recalculate the draft to include it.", f"payroll:{p['year']}-{p['month']:02d}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await s.execute(text("update hr.payroll_adjustments set status='rejected' where approval_id=:r and status='pending'"), {"r": req.id})
    await notifications.notify(s, req.requested_by_id, "payroll", f"Payroll adjustment {status}", "Nothing was added to the payroll.", f"payroll:{req.payload['year']}-{req.payload['month']:02d}")


async def _describe(s: AsyncSession, req) -> dict:
    """The HR manager sees each person and amount (the assistant does not: `amounts` is hidden from it)."""
    p = req.payload
    names = dict((await s.execute(text("select code, full_name from hr.employees where code = any(:c)"), {"c": [x["code"] for x in p["lines"]]})).all())
    shown = p["lines"][:50]
    return {"period": f"{p['year']}-{p['month']:02d}", "kind": p["kind"].replace("_", " "), "paid_or_deducted": "deducted" if p["kind"] in ALL_DEDUCTIONS else "paid",
            "reason": p["note"], "people": len(p["lines"]), "total": p["total"],
            "amounts": {f"{x['code']} {names.get(x['code'], '')}".strip(): x["amount"] for x in shown},
            "note": ("" if len(p["lines"]) <= 50 else f"The first 50 of {len(p['lines'])} people are shown. ") +
                    "Approving adds these lines to the month's payroll when the draft is recalculated. It does not pay anyone."}


approvals.register("payroll_adjustment", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
approvals.AGENT_HIDDEN |= {"amounts"}
