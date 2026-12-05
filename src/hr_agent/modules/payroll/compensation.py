"""Salary: a person's pay over time, and salary revisions through the approval engine.

`salary_history` is the source of truth: payroll pays, for each month, the newest history row that starts on or before its last day, and
the page shows the row in force today as current and later rows as scheduled. `salary_structures` holds the latest agreed pay (it may be
scheduled) for the checks that compare against it.

Maker-checker: the payroll officer proposes (`compensation.propose`), the HR manager approves. Nobody proposes or approves their own pay;
a change for someone who holds the HR manager role goes to their reporting manager instead. A revision starts on the 1st of a month
(payroll pays one gross for the whole month), after the latest change already agreed, and never inside a month whose payroll is validated,
approved or handed to Finance. The new gross must sit inside the designation's pay band. Approval re-checks all of that, then writes the
history row and the structure in one transaction.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.discipline import holds
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import policy, rules

MAX_LEAD_DAYS = 366
LOCKED = ("validated", "approved", "handed_to_finance")
CURRENT = ("active", "probation")


def _pay(gross: int, since: date, structure=None) -> dict:
    basic, house, medical, conveyance = rules.split_gross(gross, structure)  # the same split the salary slip shows
    return {"basic": basic, "house_rent": house, "medical": medical, "conveyance": conveyance, "gross": gross, "effective_from": since.isoformat()}


async def salary(ctx: HRRequestContext, code: str) -> dict:
    rbac.authorize(ctx, "compensation.read")
    async with db.session() as s, s.begin():
        e = (await s.execute(text("select e.id, e.code, e.full_name, g.title, g.gross_min, g.gross_max from hr.employees e join hr.designations g on g.id=e.designation_id "
                                  "where e.code=:c"), {"c": code.upper()})).first()
        if not e:
            raise NotFound(f"No employee {code}.")
        hist = (await s.execute(text("select effective_date, old_gross, new_gross, reason from hr.salary_history where employee_id=:i order by effective_date desc, id desc"),
                                {"i": e[0]})).all()
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="compensation.read", target=f"employee:{e[0]}", status="ok", meta=None))
        structure = (await policy.current(s))[1].salary_structure
    today = clock.today()
    now = next((h for h in hist if h[0] <= today), None)
    return {"employee_code": e[1], "full_name": e[2], "designation": e[3], "pay_band": {"min": e[4], "max": e[5]},
            "current": _pay(now[2], now[0], structure) if now else None,
            "scheduled": [{"effective_date": h[0].isoformat(), "new_gross": h[2], "reason": h[3]} for h in reversed(hist) if h[0] > today],
            "history": [{"effective_date": h[0].isoformat(), "old_gross": h[1], "new_gross": h[2], "reason": h[3]} for h in hist]}


async def _locked_until(s: AsyncSession) -> date | None:
    """The last day of the latest month whose payroll is past draft: pay before then cannot change."""
    r = (await s.execute(text("select year, month from hr.payroll_runs where status = any(:st) order by year desc, month desc limit 1"), {"st": list(LOCKED)})).first()
    if not r:
        return None
    nxt = date(r[0] + (r[1] == 12), r[1] % 12 + 1, 1)
    return nxt - timedelta(days=1)


async def _latest(s: AsyncSession, employee_id: int):
    """(effective_date, gross) of the newest agreed change, scheduled or not."""
    return (await s.execute(text("select effective_date, new_gross from hr.salary_history where employee_id=:i order by effective_date desc, id desc limit 1"),
                            {"i": employee_id})).first()


async def _check(s: AsyncSession, e, new_gross: int, effective_date: date, latest) -> None:
    """The rules a revision must meet, both when proposed and when approved. `e` is (id, code, status, gross_min, gross_max)."""
    if e[2] not in CURRENT:
        raise Invalid(f"{e[1]} is not a current employee.")
    if not e[3] <= new_gross <= e[4]:
        raise Invalid(f"The new gross is outside the designation's pay band ({e[3]:,} to {e[4]:,}). Change the band or the designation first.")
    if latest and effective_date <= latest[0]:
        raise Invalid(f"The latest agreed change starts {latest[0].isoformat()}; a new one must start after it.")
    if latest and new_gross > latest[1] and (until := await holds.withheld_until(s, e[0], effective_date)):
        raise Invalid(f"An increment is withheld for {e[1]} until {until.isoformat()} (a disciplinary decision). Start the change after that.")
    locked = await _locked_until(s)
    if locked and effective_date <= locked:
        raise Invalid(f"Payroll up to {locked.isoformat()} is already validated or paid. Start the change after that; Finance corrects past months by adjustment.")


async def _approver(s: AsyncSession, employee_id: int) -> int | None:
    """None: any HR manager decides. For someone who is an HR manager: their reporting manager, who must be able to decide approvals."""
    r = (await s.execute(text("select u.role, e.manager_id, mu.role from hr.employees e left join hr.users u on u.employee_id=e.id "
                              "left join hr.users mu on mu.employee_id=e.manager_id where e.id=:i"), {"i": employee_id})).first()
    if not r or r[0] != "hr_manager":
        return None
    if r[1] is None or "approval.decide" not in rbac.PERMISSIONS.get(r[2] or "", set()):
        raise Invalid("This person is an HR manager: their pay change goes to their reporting manager, and they have none who can approve. Set one first.")
    return r[1]


async def propose_revision(ctx: HRRequestContext, code: str, new_gross: int, effective_date: date, reason: str) -> dict:
    rbac.authorize(ctx, "compensation.propose")
    reason = reason.strip()
    if not reason:
        raise Invalid("Give the reason for the change (for example annual increment or market adjustment).")
    if effective_date.day != 1:
        raise Invalid("A pay change starts on the 1st of a month: payroll pays one gross for the whole month.")
    if effective_date > clock.today() + timedelta(days=MAX_LEAD_DAYS):
        raise Invalid("The change can start at most a year ahead.")
    async with db.session() as s, s.begin():
        e = (await s.execute(text("select e.id, e.code, e.status, g.gross_min, g.gross_max from hr.employees e join hr.designations g on g.id=e.designation_id where e.code=:c"),
                             {"c": code.upper()})).first()
        if not e:
            raise NotFound(f"No employee {code}.")
        if e[0] == ctx.employee_id:
            raise NotAllowed("You cannot propose a change to your own pay.")
        latest = await _latest(s, e[0])
        await _check(s, e, new_gross, effective_date, latest)
        old = latest[1] if latest else None
        if old == new_gross:
            raise Invalid("That is the latest agreed pay.")
        if (await s.execute(text("select 1 from approval.requests where type='salary_revision' and status='pending' and payload->>'employee_code'=:c"), {"c": e[1]})).first():
            raise Conflict(f"{e[1]} already has a salary change waiting for approval.")
        approver = await _approver(s, e[0])
        payload = {"employee_code": e[1], "old_gross": old, "after": latest[0].isoformat() if latest else None, "new_gross": new_gross,
                   "effective_date": effective_date.isoformat(), "reason": reason[:80]}
        req = await approvals.create(s, type_="salary_revision", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=approver)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="compensation.propose", target=f"employee:{e[0]}", status="ok", meta={"approval_id": req.id}))
    return {"submitted": True, "approval_id": req.id, "status": "pending", "approver": "their reporting manager" if approver else "HR manager", "employee_code": e[1]}


# ---- approval handler --------------------------------------------------------------------------------------------------------
async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    e = (await s.execute(text("select e.id, e.code, e.status, g.gross_min, g.gross_max from hr.employees e join hr.designations g on g.id=e.designation_id "
                              "where e.code=:c for update of e"), {"c": p["employee_code"]})).first()
    if e[0] == approver_id:
        raise NotAllowed("You cannot approve a change to your own pay.")
    old = (await s.execute(text("select gross from hr.salary_structures where employee_id=:i for update"), {"i": e[0]})).scalar()
    latest = await _latest(s, e[0])
    if (latest[0].isoformat() if latest else None, latest[1] if latest else None) != (p.get("after"), p["old_gross"]):
        raise Conflict("The pay changed since this was proposed; propose again.")
    eff = date.fromisoformat(p["effective_date"])
    try:
        await _check(s, e, p["new_gross"], eff, latest)  # status, band and payroll lock may have changed while this waited
    except Invalid as exc:
        raise Conflict(f"{exc} Nothing was changed; propose again.") from None
    basic, house, medical, conveyance = rules.split_gross(p["new_gross"], (await policy.current(s))[1].salary_structure)
    if old is None:
        await s.execute(text("insert into hr.salary_structures (employee_id, basic, house_rent, medical, conveyance, gross, effective_from) values (:i,:b,:h,:m,:c,:g,:d)"),
                        {"i": e[0], "b": basic, "h": house, "m": medical, "c": conveyance, "g": p["new_gross"], "d": eff})
    else:
        await s.execute(text("update hr.salary_structures set basic=:b, house_rent=:h, medical=:m, conveyance=:c, gross=:g, effective_from=:d where employee_id=:i"),
                        {"i": e[0], "b": basic, "h": house, "m": medical, "c": conveyance, "g": p["new_gross"], "d": eff})
    await s.execute(text("insert into hr.salary_history (employee_id, effective_date, old_gross, new_gross, reason) values (:i,:d,:o,:n,:r)"),
                    {"i": e[0], "d": eff, "o": p["old_gross"], "n": p["new_gross"], "r": f"Revision: {p['reason']}"[:80]})
    # the person learns that their pay changed, not by how much in a notice: the slip shows it
    await notifications.notify(s, e[0], "payroll", "Your salary has been revised", f"Effective {eff.isoformat()}. Your salary slip for that month will show it.", None)
    await notifications.notify(s, req.requested_by_id, "payroll", "Salary change approved", f"The change for {p['employee_code']} was approved.", None)


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await notifications.notify(s, req.requested_by_id, "payroll", f"Salary change {status}", f"The change for {req.payload['employee_code']} was {status}.", None)


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    e = (await s.execute(text("select e.full_name, g.title, g.gross_min, g.gross_max from hr.employees e join hr.designations g on g.id=e.designation_id where e.code=:c"),
                         {"c": p["employee_code"]})).first()
    change = None if not p["old_gross"] else round((p["new_gross"] - p["old_gross"]) * 100 / p["old_gross"], 1)
    return {"employee_code": p["employee_code"], "employee_name": e[0], "designation": e[1], "current_gross": p["old_gross"], "new_gross": p["new_gross"],
            "change_pct": change, "pay_band": f"{e[2]:,} to {e[3]:,}", "effective_date": p["effective_date"], "reason": p["reason"]}


approvals.register("salary_revision", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
approvals.AGENT_HIDDEN |= {"employee_name", "current_gross", "new_gross", "change_pct", "pay_band"}  # pay is for the human approver, never the assistant
