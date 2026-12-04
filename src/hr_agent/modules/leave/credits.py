"""Leave credits: days added to a person's leave, always approved by someone else first.

- Compensatory day (`worked_day`): someone who worked on a weekly holiday, a public holiday or a rostered day off asks for one
  compensatory leave day for it. The day must show at least the policy's `min_worked_minutes` in attendance and fall in an open payroll
  month. The line manager approves (the HR manager when there is none). An approved day is not paid as overtime (`payroll/overtime.py`):
  it is leave or overtime pay, never both, and approval is refused once the month is handed to Finance.
- Manual credit (`manual`): HR adds days to any leave type except unpaid, with a reason; the HR manager approves (never their own).
  A yearly type adds to that year's `entitled`; compensatory days get an expiry like earned ones.

Compensatory days lapse `expires_after_days` after the day worked (manual ones: after approval). They are not a yearly balance:
`allocate` matches compensatory leave requests (pending or approved, by end date) to credits (earliest expiry first) usable by the
day the leave starts (a worked day: from the next day; a manual credit: from the day it is approved) and not expiring before it ends.
Approvers: a claim goes to the line manager when they have an active login that can decide approvals, otherwise to the HR managers.
A manual credit goes to the HR managers, or, for an HR manager, to their own reporting manager; nobody approves their own. What is left over and not expired is available. A daily task warns a week
before unused days lapse.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.attendance.rosters import shifts_on
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.leave import balances as leave_balances
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import locks
from hr_agent.modules.payroll.compensation import _approver

COMP = "compensatory"
MAX_MANUAL_DAYS = 30
REMIND_DAYS = 7


async def rules(s: AsyncSession) -> tuple[int, int] | None:
    """(expires_after_days, min_worked_minutes) of the compensatory policy, or None when the company does not offer it."""
    r = (await s.execute(text("select expires_after_days, min_worked_minutes from hr.leave_policies where leave_type=:t"), {"t": COMP})).first()
    return (r[0], r[1]) if r and r[0] and r[1] else None


def allocate(credits: list[tuple[int, date, date, int]], leaves: list[tuple[int, date, date, int]]) -> tuple[dict[int, int], dict[int, int]]:
    """credits (id, usable_from, expires_on, days); leaves (id, start, end, days). Returns (days left per credit, days short per leave)."""
    left = {c[0]: c[3] for c in credits}
    short: dict[int, int] = {}
    for lid, start, end, need in sorted(leaves, key=lambda x: (x[2], x[0])):
        for cid, usable, expires, _ in sorted(credits, key=lambda x: (x[2], x[0])):
            if need and left[cid] and usable <= start and expires >= end:
                take = min(need, left[cid])
                left[cid] -= take
                need -= take
        if need:
            short[lid] = need
    return left, short


async def _comp_state(s: AsyncSession, employee_id: int):
    credits = [tuple(r) for r in await s.execute(text(
        "select id, coalesce(work_date + 1, (decided_at at time zone :tz)::date), expires_on, days from hr.leave_credits where employee_id=:e "
        "and leave_type=:t and status='approved'"), {"e": employee_id, "t": COMP, "tz": clock.TZ_NAME})]
    leaves = [tuple(r) for r in await s.execute(text(
        "select id, start_date, end_date, days from hr.leave_requests where employee_id=:e and leave_type=:t and status in ('pending','approved')"),
        {"e": employee_id, "t": COMP})]
    return credits, leaves


async def available_for(s: AsyncSession, employee_id: int, start: date, end: date) -> int:
    """Compensatory days a new request for [start, end] could use, after the person's existing compensatory leave is matched."""
    credits, leaves = await _comp_state(s, employee_id)
    left, _ = allocate(credits, leaves)
    return sum(left[c[0]] for c in credits if c[1] <= start and c[2] >= end)


async def summary(s: AsyncSession, employee_id: int) -> dict | None:
    """The compensatory line of the balance screen, or None when the person never had a compensatory day."""
    credits, leaves = await _comp_state(s, employee_id)
    if not credits and not leaves:
        return None
    t = clock.today()
    left, _ = allocate(credits, leaves)
    lapsed = sum(left[c[0]] for c in credits if c[2] < t)
    used = sum(x[3] for x in leaves if x[2] < t)
    pending = sum(x[3] for x in leaves if x[2] >= t)
    available = sum(left[c[0]] for c in credits if c[2] >= t)
    return {"leave_type": COMP, "year": t.year, "entitled": sum(c[3] for c in credits) - lapsed, "used": used, "pending_or_upcoming": pending,
            "available": available}


async def _day_off(s: AsyncSession, employee_id: int, day: date) -> bool:
    if (await s.execute(text("select 1 from hr.holidays where holiday_date=:d"), {"d": day})).first():
        return True
    on = (await shifts_on(s, [employee_id], day, day))[(employee_id, day)]
    return on["day_off"] if on["rostered"] else not clock.is_work_day(day, set())


def _row(r) -> dict:
    return {"id": r[0], "employee_code": r[1], "employee_name": r[2], "leave_type": r[3], "kind": r[4], "days": r[5], "year": r[6],
            "work_date": r[7].isoformat() if r[7] else None, "expires_on": r[8].isoformat() if r[8] else None, "reason": r[9], "status": r[10],
            "created_at": r[11].isoformat()}


_LIST = ("select c.id, e.code, e.full_name, c.leave_type, c.kind, c.days, c.year, c.work_date, c.expires_on, c.reason, c.status, c.created_at "
         "from hr.leave_credits c join hr.employees e on e.id=c.employee_id ")


async def claim(ctx: HRRequestContext, work_date: date, note: str | None) -> dict:
    """Ask for a compensatory day for working on a day off."""
    rbac.authorize(ctx, "leave.submit_self")
    note = (note or "").strip()[:200] or "Worked on a day off"
    async with db.session() as s, s.begin():
        await s.execute(text("select id from hr.employees where id=:i for update"), {"i": ctx.employee_id})
        r = await rules(s)
        if r is None:
            raise Invalid("The company does not offer compensatory leave.")
        expires_after, min_minutes = r
        t = clock.today()
        if work_date > t:
            raise Invalid("Ask after the day was worked.")
        if work_date + timedelta(days=expires_after) < t:
            raise Invalid(f"A compensatory day lapses {expires_after} days after the day worked; {work_date.isoformat()} is too long ago.")
        await locks.ensure_open(s, work_date, what="This day")
        if not await _day_off(s, ctx.employee_id, work_date):
            raise Invalid(f"{work_date.isoformat()} was a working day for you. Only work on a weekly holiday, public holiday or rostered day off earns a day.")
        worked = (await s.execute(text("select worked_minutes from hr.attendance_records where employee_id=:e and work_date=:d"),
                                  {"e": ctx.employee_id, "d": work_date})).scalar()
        if (worked or 0) < min_minutes:
            raise Invalid(f"Attendance shows {worked or 0} minutes worked on {work_date.isoformat()}; a compensatory day needs at least {min_minutes}.")
        if (await s.execute(text("select 1 from hr.leave_credits where employee_id=:e and work_date=:d and kind='worked_day' and status in ('pending','approved')"),
                            {"e": ctx.employee_id, "d": work_date})).first():
            raise Conflict(f"You already asked for a compensatory day for {work_date.isoformat()}.")
        mgr, code = (await s.execute(text("select manager_id, code from hr.employees where id=:i"), {"i": ctx.employee_id})).one()
        mgr = await approvals.deciding_manager(s, mgr)
        cid = (await s.execute(text(
            "insert into hr.leave_credits (employee_id, leave_type, kind, days, work_date, expires_on, reason, status, requested_by_id, created_at) "
            "values (:e,:t,'worked_day',1,:d,:x,:r,'pending',:e,:n) returning id"),
            {"e": ctx.employee_id, "t": COMP, "d": work_date, "x": work_date + timedelta(days=expires_after), "r": note, "n": clock.now()})).scalar_one()
        req = await approvals.create(s, type_="leave_credit", payload={"credit_id": cid, "employee_code": code, "leave_type": COMP, "days": 1,
                                                                        "work_date": work_date.isoformat()},
                                     requested_by_id=ctx.employee_id, required_role="manager" if mgr else "hr_manager", approver_id=mgr)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="leave.claim_comp_day", target=f"leave_credit:{cid}", status="ok",
                         meta={"approval_id": req.id}))
    return {"credit_id": cid, "approval_id": req.id, "status": "pending", "approver": "reporting manager" if mgr else "HR manager",
            "expires_on": (work_date + timedelta(days=expires_after)).isoformat()}


async def mine(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "leave.read_self")
    async with db.session() as s:
        r = await rules(s)
        rows = (await s.execute(text(_LIST + "where c.employee_id=:e order by c.created_at desc, c.id desc limit 50"), {"e": ctx.employee_id})).all()
        credits, leaves = await _comp_state(s, ctx.employee_id)
    left, _ = allocate(credits, leaves)
    out = []
    for x in map(_row, rows):
        if x["leave_type"] == COMP and x["status"] == "approved":
            x["days_left"] = left.get(x["id"], 0)
        out.append(x)
    return {"offered": r is not None, "expires_after_days": r[0] if r else None, "min_worked_minutes": r[1] if r else None, "credits": out}


async def credit(ctx: HRRequestContext, employee_code: str, leave_type: str, days: int, year: int | None, reason: str) -> dict:
    """HR adds leave days to someone's balance; the HR manager approves."""
    rbac.authorize(ctx, "leave.adjust")
    code, reason = employee_code.strip().upper(), reason.strip()
    if not 1 <= days <= MAX_MANUAL_DAYS:
        raise Invalid(f"Credit 1 to {MAX_MANUAL_DAYS} days at a time.")
    if len(reason) < 5:
        raise Invalid("Give the reason for the credit.")
    t = clock.today()
    async with db.session() as s, s.begin():
        emp = (await s.execute(text("select id, gender from hr.employees where code=:c and status in ('active','probation') for update"), {"c": code})).first()
        if emp is None:
            raise NotFound(f"No current employee {code}.")
        if emp[0] == ctx.employee_id:
            raise NotAllowed("You cannot credit your own leave.")
        pol = (await s.execute(text("select annual_quota, gender from hr.leave_policies where leave_type=:t"), {"t": leave_type})).first()
        if pol is None or leave_type == "unpaid":
            raise Invalid(f"Leave type '{leave_type}' cannot be credited.")
        if pol[1] and pol[1] != emp[1]:
            raise Invalid(f"{leave_type.title()} leave does not apply to {code}.")
        expires = None
        if leave_type == COMP:
            r = await rules(s)
            if r is None:
                raise Invalid("The company does not offer compensatory leave.")
            year = None  # lapses `expires_after_days` after approval (set then)
        else:
            year = year or t.year
            if year not in (t.year, t.year + 1):
                raise Invalid(f"Credit this year's or next year's balance ({t.year} or {t.year + 1}).")
            await leave_balances.ensure(s, emp[0], year)
        cid = (await s.execute(text(
            "insert into hr.leave_credits (employee_id, leave_type, kind, days, year, expires_on, reason, status, requested_by_id, created_at) "
            "values (:e,:t,'manual',:n,:y,:x,:r,'pending',:b,:now) returning id"),
            {"e": emp[0], "t": leave_type, "n": days, "y": year, "x": expires, "r": reason[:200], "b": ctx.employee_id, "now": clock.now()})).scalar_one()
        approver = await _approver(s, emp[0])  # an HR manager's own credit goes to their reporting manager
        req = await approvals.create(s, type_="leave_credit", payload={"credit_id": cid, "employee_code": code, "leave_type": leave_type, "days": days,
                                                                        "year": year},
                                     requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=approver)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="leave.credit", target=f"leave_credit:{cid}", status="ok",
                         meta={"approval_id": req.id, "employee": code, "leave_type": leave_type, "days": days}))
    return {"credit_id": cid, "approval_id": req.id, "status": "pending", "approver": "their reporting manager" if approver else "HR manager",
            "expires_on": None}


async def recent(ctx: HRRequestContext, limit: int = 100) -> list[dict]:
    rbac.authorize(ctx, "leave.adjust")
    async with db.session() as s:
        rows = (await s.execute(text(_LIST + "order by c.created_at desc, c.id desc limit :n"), {"n": max(1, min(limit, 200))})).all()
    return [_row(r) for r in rows]


async def set_rules(ctx: HRRequestContext, expires_after_days: int, min_worked_minutes: int) -> dict:
    """The HR manager offers compensatory leave (or changes its rules)."""
    rbac.authorize(ctx, "leave.policy")
    if not 7 <= expires_after_days <= 365 or not 60 <= min_worked_minutes <= 720:
        raise Invalid("A day lapses after 7 to 365 days, and needs 60 to 720 minutes of work.")
    async with db.session() as s, s.begin():
        await s.execute(text(
            "insert into hr.leave_policies (leave_type, name, annual_quota, carry_forward_max, paid, requires_document, gender, version, expires_after_days, "
            "min_worked_minutes) values (:t, 'Compensatory Leave', null, 0, true, false, null, '2026.1', :x, :m) "
            "on conflict (leave_type) do update set expires_after_days=excluded.expires_after_days, min_worked_minutes=excluded.min_worked_minutes"),
            {"t": COMP, "x": expires_after_days, "m": min_worked_minutes})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="leave.policy_compensatory", target=COMP, status="ok",
                         meta={"expires_after_days": expires_after_days, "min_worked_minutes": min_worked_minutes}))
    return {"expires_after_days": expires_after_days, "min_worked_minutes": min_worked_minutes}


async def remind(today: date | None = None) -> int:
    """Daily: tell people whose unused compensatory days lapse in a week."""
    day = (today or clock.today()) + timedelta(days=REMIND_DAYS)
    n = 0
    async with db.session() as s, s.begin():
        people = (await s.execute(text("select distinct employee_id from hr.leave_credits where leave_type=:t and status='approved' and expires_on=:d"),
                                  {"t": COMP, "d": day})).scalars().all()
        for eid in people:
            credits, leaves = await _comp_state(s, eid)
            left, _ = allocate(credits, leaves)
            unused = sum(left[c[0]] for c in credits if c[2] == day)
            if unused:
                n += 1
                await notifications.notify(s, eid, "leave", "Compensatory leave lapsing",
                                           f"{unused} compensatory day(s) lapse after {day.isoformat()}. Apply for leave before then to use them.", None)
    return n


# ---- approval-engine handler ----------------------------------------------------------------
async def _lock(s: AsyncSession, req) -> tuple:
    row = (await s.execute(text("select c.employee_id, c.leave_type, c.kind, c.days, c.year, c.work_date, c.status, e.code from hr.leave_credits c "
                                "join hr.employees e on e.id=c.employee_id where c.id=:i for update of c"), {"i": req.payload["credit_id"]})).first()
    if row is None:
        raise DomainError("leave credit no longer exists")
    if (row[7], row[1], row[3]) != (req.payload["employee_code"], req.payload["leave_type"], req.payload["days"]):
        raise Conflict("Leave credit does not match the approved payload")
    if row[6] != "pending":
        raise Conflict(f"Leave credit is already {row[6]}")
    return row


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    eid, leave_type, kind, days, year, work_date, *_ = await _lock(s, req)
    if approver_id == eid:
        raise NotAllowed("You cannot approve leave credited to yourself.")
    if work_date:  # overtime for the day is dropped from pay: only while that month's payroll is open
        await locks.ensure_open(s, work_date, what="This compensatory day")
    if leave_type != COMP:
        await leave_balances.ensure(s, eid, year)
        done = await s.execute(text("update hr.leave_balances set entitled = entitled + :n where employee_id=:e and leave_type=:t and year=:y"),
                               {"n": days, "e": eid, "t": leave_type, "y": year})
        if not done.rowcount:
            raise Conflict(f"No {leave_type} balance for {year}.")
    expires = None
    if leave_type == COMP and kind == "manual":
        r = await rules(s)
        if r is None:
            raise Conflict("The company no longer offers compensatory leave.")
        expires = clock.today() + timedelta(days=r[0])
    await s.execute(text("update hr.leave_credits set status='approved', decided_by_id=:a, decided_at=:n, expires_on=coalesce(:x, expires_on) where id=:i"),
                    {"a": approver_id, "n": clock.now(), "x": expires, "i": req.payload["credit_id"]})
    what = f"for working on {work_date.isoformat()}" if work_date else "added by HR"
    await notifications.notify(s, eid, "leave_decision", "Leave credit approved", f"{days} {leave_type} leave day(s) {what} were approved.",
                               f"leave_credit:{req.payload['credit_id']}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    eid, leave_type, _kind, days, *_ = await _lock(s, req)
    await s.execute(text("update hr.leave_credits set status=:st, decided_at=:n where id=:i"),
                    {"st": "rejected" if status == "rejected" else status, "n": clock.now(), "i": req.payload["credit_id"]})
    if status == "rejected":
        await notifications.notify(s, eid, "leave_decision", "Leave credit rejected", f"Your request for {days} {leave_type} leave day(s) was rejected.",
                                   f"leave_credit:{req.payload['credit_id']}")


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    row = (await s.execute(text("select e.full_name, c.kind, c.reason, c.status, c.expires_on, a.worked_minutes from hr.leave_credits c "
                                "join hr.employees e on e.id=c.employee_id left join hr.attendance_records a on a.employee_id=c.employee_id "
                                "and a.work_date=c.work_date where c.id=:i"), {"i": p["credit_id"]})).first()
    if row is None:
        return {"summary": "Leave credit (record missing)"}
    out = {"employee_code": p["employee_code"], "employee_name": row[0], "leave_type": p["leave_type"], "days": p["days"], "kind": row[1],
           "reason": row[2], "credit_status": row[3], "expires_on": row[4].isoformat() if row[4] else None}
    if row[1] == "worked_day":
        out |= {"work_date": p["work_date"], "minutes_worked": row[5], "note": "Approving makes this a leave day instead of overtime pay."}
    else:
        out["year"] = p.get("year")
    return out


approvals.register("leave_credit", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
