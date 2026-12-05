"""Staff loans and salary advances (S2 carry-over). People only: the assistant has no tool here.

Pay-policy data (`Policy.loans`), off until the HR manager turns it on. A confirmed employee (not on probation, no exit date) with no
loan still open asks for an amount up to `max_multiple_of_basic` times their basic, over at most `max_months` months. Interest-free:
equal monthly instalments, the last one taking the rounding remainder; an instalment may be at most `max_instalment_percent_of_gross`
of gross (HR/legal confirm this against the Labour Act limit on deductions from wages).

The HR manager approves (an HR manager's own loan goes to their reporting manager). Approval writes the payroll adjustments at once:
`loan_disbursement` (paid, not taxed) in the next open month and one `loan_recovery` a month for the following months, all with the
loan's approval id. A person who leaves has every instalment from the exit month on deducted in the final settlement.
Repaid = instalments in runs handed to Finance that paid the person, plus those an approved final settlement deducted (`_DEDUCTED`). Early repayment or a changed schedule is not handled here: shortcut: payroll corrects
it with a recovery or arrear adjustment; add a reschedule workflow when a company needs it.
"""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotAllowed
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import adjustments, policy
from hr_agent.modules.payroll.compensation import _approver

MAX_REASON = 200


def schedule(amount: int, months: int) -> list[int]:
    """Equal instalments; the last takes the remainder so they add up to the amount."""
    each = amount // months
    return [each] * (months - 1) + [amount - each * (months - 1)]


async def _gross(s: AsyncSession, eid: int) -> int | None:
    return (await s.execute(text("select new_gross from hr.salary_history where employee_id=:e and effective_date <= :d order by effective_date desc, id desc limit 1"),
                            {"e": eid, "d": clock.today()})).scalar()


# An instalment (adjustment `a`) is deducted once it is in a run handed to Finance that paid the person, or in their approved final
# settlement, which takes every instalment from the exit month on (after it, for a month-end leaver: they are in that month's run).
_DEDUCTED = (
    "exists (select 1 from hr.payroll_runs r join hr.payroll_records pr on pr.run_id=r.id and pr.employee_id=a.employee_id "
    "        where r.year=a.year and r.month=a.month and r.status='handed_to_finance') "
    "or exists (select 1 from hr.final_settlements f where f.employee_id=a.employee_id and f.status='approved' and f.created_at >= a.created_at "  # this loan's
    "        and a.year * 12 + a.month >= extract(year from f.last_working_day) * 12 + extract(month from f.last_working_day) "
    "           + case when extract(day from f.last_working_day + 1) = 1 then 1 else 0 end)")


async def _rows(s: AsyncSession, where: str, p: dict) -> list[dict]:
    rows = (await s.execute(text(
        "select l.id, e.code, e.full_name, l.amount, l.months, l.instalment, l.reason, l.status, l.first_year, l.first_month, l.created_at, "
        "(select coalesce(sum(a.amount),0)::int from hr.payroll_adjustments a where a.approval_id=l.approval_id and a.kind='loan_recovery' "
        " and a.status='approved' and (" + _DEDUCTED + ")), "
        "exists (select 1 from hr.final_settlements f where f.employee_id=l.employee_id and f.status='approved' and f.created_at >= l.created_at) "
        "from hr.loans l join hr.employees e on e.id=l.employee_id " + where + " order by l.created_at desc, l.id desc limit 200"), p)).all()
    out = []
    for r in rows:
        repaid, done = int(r[11]), r[7] == "approved" and int(r[11]) >= r[3]
        out.append({"id": r[0], "employee_code": r[1], "employee_name": r[2], "amount": r[3], "months": r[4], "instalment": r[5], "reason": r[6],
                    "status": ("settled" if r[12] else "repaid") if done else r[7], "paid_with": f"{r[8]}-{r[9]:02d}" if r[8] else None,
                    "created_at": r[10].isoformat(), "repaid": repaid, "remaining": max(r[3] - repaid, 0) if r[7] == "approved" else 0})
    return out


async def mine(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s:
        _, pol = await policy.current(s)
        rows = await _rows(s, "where l.employee_id=:e", {"e": ctx.employee_id})
        g = await _gross(s, ctx.employee_id)
    lo = pol.loans
    return {"offered": lo.enabled, "max_amount": int(policy.base_amount(g, "basic", pol.salary_structure) * lo.max_multiple_of_basic) if g and lo.enabled else 0,
            "max_months": lo.max_months, "max_instalment": int(g * lo.max_instalment_percent_of_gross / 100) if g and lo.enabled else 0, "loans": rows}


async def listing(ctx: HRRequestContext) -> list[dict]:
    if not rbac.can(ctx, "payroll.prepare"):
        rbac.authorize(ctx, "benefits.manage")
    async with db.session() as s:
        # HR executives do not see the HR managers' own loans
        return await _rows(s, "" if ctx.role == "hr_manager" or rbac.can(ctx, "payroll.prepare") else
                           "where not exists (select 1 from hr.users x where x.employee_id=l.employee_id and x.role='hr_manager')", {})


async def request(ctx: HRRequestContext, amount: int, months: int, reason: str) -> dict:
    rbac.authorize(ctx, "benefits.self")
    reason = " ".join((reason or "").split())
    if not 3 <= len(reason) <= MAX_REASON:
        raise Invalid("Say what the loan is for (3 to 200 characters).")
    if amount < 1 or months < 1:
        raise Invalid("Give an amount and a number of months.")
    eid = ctx.employee_id
    async with db.session() as s, s.begin():
        emp = (await s.execute(text("select code, status, exit_date from hr.employees where id=:i for update"), {"i": eid})).one()
        _, pol = await policy.current(s)
        lo = pol.loans
        if not lo.enabled:
            raise Invalid("The company does not offer staff loans.")
        if emp[1] != "active" or emp[2] is not None:
            raise Invalid("Loans are for confirmed staff who are not leaving.")
        g = await _gross(s, eid)
        if not g:
            raise Invalid("No salary on record.")
        cap = int(policy.base_amount(g, "basic", pol.salary_structure) * lo.max_multiple_of_basic)
        if amount > cap:
            raise Invalid(f"You can borrow at most {cap:,} BDT ({lo.max_multiple_of_basic:g} times your basic).")
        if amount < months:
            raise Invalid("Each monthly instalment must be at least 1 BDT; take fewer months.")
        if months > lo.max_months:
            raise Invalid(f"A loan is repaid over at most {lo.max_months} months.")
        inst = schedule(amount, months)
        limit = int(g * lo.max_instalment_percent_of_gross / 100)
        if max(inst) > limit:
            raise Invalid(f"A monthly instalment may be at most {limit:,} BDT ({lo.max_instalment_percent_of_gross:g}% of gross); take more months.")
        for x in await _rows(s, "where l.employee_id=:e and l.status in ('pending','approved')", {"e": eid}):
            if x["status"] == "pending" or x["remaining"] > 0:
                raise Conflict("You already have a loan open; repay it first.")
        approver = await _approver(s, eid)
        lid = (await s.execute(text("insert into hr.loans (employee_id, amount, months, instalment, reason, status, created_at) "
                                    "values (:e,:a,:m,:i,:r,'pending',:t) returning id"),
                               {"e": eid, "a": amount, "m": months, "i": inst[0], "r": reason, "t": clock.now()})).scalar_one()
        req = await approvals.create(s, type_="loan", payload={"loan_id": lid, "employee_code": emp[0], "amount": amount, "months": months},
                                     requested_by_id=eid, required_role="hr_manager", approver_id=approver)
        await s.execute(text("update hr.loans set approval_id=:r where id=:i"), {"r": req.id, "i": lid})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.loan_request", target=f"loan:{lid}", status="ok",
                         meta={"amount": amount, "months": months, "approval_id": req.id}))
    return {"loan_id": lid, "approval_id": req.id, "status": "pending", "instalment": inst[0],
            "approver": "their reporting manager" if approver else "HR manager"}


async def cancel(ctx: HRRequestContext, loan_id: int) -> dict:
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s, s.begin():
        ap = (await s.execute(text("select id from approval.requests where type='loan' and status='pending' and (payload->>'loan_id')::int=:i "
                                   "and requested_by_id=:e for update"), {"i": loan_id, "e": ctx.employee_id})).first()
        if ap is None:
            raise Conflict("No pending loan request with that id was found for you.")
        await approvals.close(s, await s.get(ApprovalRequest, ap[0]), "cancelled")
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="payroll.loan_cancel", target=f"loan:{loan_id}", status="ok", meta=None))
    return {"loan_id": loan_id, "status": "cancelled"}


# ---- approval-engine handler: loan --------------------------------------------------------------------------------------------------------------
async def _lock(s: AsyncSession, req) -> tuple:
    p = req.payload
    row = (await s.execute(text("select l.employee_id, l.amount, l.months, l.status, e.code from hr.loans l join hr.employees e on e.id=l.employee_id "
                                "where l.id=:i for update of l"), {"i": p["loan_id"]})).first()
    if row is None:
        raise DomainError("loan no longer exists")
    if (row[4], row[1], row[2]) != (p["employee_code"], p["amount"], p["months"]):
        raise Conflict("The loan does not match the approval request")
    if row[3] != "pending":
        raise Conflict(f"The loan is already {row[3]}")
    return row


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    eid, amount, months, *_ = await _lock(s, req)
    if approver_id == eid:
        raise NotAllowed("You cannot approve your own loan.")
    # employee row locked like settlement.propose does, so a settlement and this approval cannot pass each other
    leaving = (await s.execute(text("select exit_date from hr.employees where id=:i for update"), {"i": eid})).scalar()
    if leaving or (await s.execute(text("select 1 from hr.final_settlements f where f.employee_id=:e and f.status in ('pending','approved') "
                                        "and f.last_working_day >= (select x.join_date from hr.employees x where x.id=f.employee_id)"), {"e": eid})).first():  # this employment's (a re-hire's old one does not count)
        raise Conflict("This person is leaving or their final settlement is prepared; reject the loan.")
    y, m = await adjustments.next_open_month(s)
    lid, now = req.payload["loan_id"], clock.now()
    rows = [{"y": y, "m": m, "k": "loan_disbursement", "a": amount, "n": f"Loan #{lid}"}]
    for i, x in enumerate(schedule(amount, months), start=1):
        yy, mm = divmod(y * 12 + m - 1 + i, 12)
        rows.append({"y": yy, "m": mm + 1, "k": "loan_recovery", "a": x, "n": f"Loan #{lid} instalment {i} of {months}"})
    await s.execute(text("insert into hr.payroll_adjustments (employee_id, year, month, kind, amount, note, status, approval_id, created_by_id, created_at) "
                         "values (:e,:y,:m,:k,:a,:n,'approved',:r,:e,:t)"), [{**r, "e": eid, "r": req.id, "t": now} for r in rows])
    await s.execute(text("update hr.loans set status='approved', first_year=:y, first_month=:m, decided_at=:t where id=:i"), {"y": y, "m": m, "t": now, "i": lid})
    await notifications.notify(s, eid, "payroll", "Loan approved",
                               f"{amount:,} BDT will be paid with the {y}-{m:02d} salary and repaid over the next {months} month(s).", f"loan:{lid}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    eid, amount, *_ = await _lock(s, req)
    await s.execute(text("update hr.loans set status=:st, decided_at=:t where id=:i"), {"st": status, "t": clock.now(), "i": req.payload["loan_id"]})
    if status != "cancelled":
        await notifications.notify(s, eid, "payroll", f"Loan {status}", f"Your loan request of {amount:,} BDT was {status}.", f"loan:{req.payload['loan_id']}")


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    r = (await s.execute(text("select e.full_name, l.reason, l.instalment, l.employee_id from hr.loans l join hr.employees e on e.id=l.employee_id where l.id=:i"),
                         {"i": p["loan_id"]})).first()
    if r is None:
        return {"summary": "Loan (record missing)"}
    return {"employee_code": p["employee_code"], "employee_name": r[0],
            "loan_terms": {"amount": p["amount"], "months": p["months"], "monthly_instalment": r[2], "gross": await _gross(s, r[3]), "reason": r[1]},
            "note": "Interest-free. Approving pays it with the next open month's salary and deducts the instalments from the months after."}


approvals.register("loan", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
