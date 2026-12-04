"""Home office (work from home): asked for in advance, approved by the line manager, capped per month by policy.

- The HR manager switches home office on or off and sets the most days a person may work from home in a calendar month.
- An employee asks for a date range from today on, within one calendar month. Only scheduled work days count (`absences.scheduled`:
  a rostered shift, or no roster entry and not a weekly or public holiday). The range must not overlap the person's own pending or
  approved home office or leave, and pending plus approved days in the month must stay within the cap.
- The line manager approves (the HR manager when there is none); nobody approves their own. Approval is refused once that month's
  payroll is approved.
- An approved day is a full present day: attendance `home_office`, 480 minutes worked, never late or absent, no overtime. It replaces
  an `absent` mark but never office punches already recorded; a later attendance import with punches for the day wins (they came in).
- A rejected, cancelled or expired request re-checks its past days for absences.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotAllowed
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.attendance import absences
from hr_agent.modules.attendance.rosters import shifts_on
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import locks

FULL_DAY_MINUTES = 480
MAX_CAP = 22


async def policy(s: AsyncSession) -> tuple[bool, int]:
    r = (await s.execute(text("select enabled, max_days_per_month from hr.home_office_policy where id=1"))).first()
    return (bool(r[0]), r[1]) if r else (False, 0)


async def _work_days(s: AsyncSession, eid: int, start: date, end: date) -> list[date]:
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    on = await shifts_on(s, [eid], start, end)
    hol = await absences.holidays(s, start, end)
    return [d for d in days if absences.scheduled(on.get((eid, d)), d, hol)]


async def mine(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "leave.read_self")
    t = clock.today()
    async with db.session() as s:
        enabled, cap = await policy(s)
        rows = (await s.execute(text("select id, start_date, end_date, days, reason, status, created_at from hr.home_office_requests "
                                     "where employee_id=:e order by start_date desc, id desc limit 50"), {"e": ctx.employee_id})).all()
        used = (await s.execute(text("select coalesce(sum(days),0) from hr.home_office_requests where employee_id=:e and status in ('pending','approved') "
                                     "and date_trunc('month', start_date) = date_trunc('month', cast(:t as date))"), {"e": ctx.employee_id, "t": t})).scalar()
    return {"enabled": enabled, "max_days_per_month": cap, "used_this_month": int(used),
            "requests": [{"id": r[0], "start_date": r[1].isoformat(), "end_date": r[2].isoformat(), "days": r[3], "reason": r[4], "status": r[5],
                          "created_at": r[6].isoformat()} for r in rows]}


async def request(ctx: HRRequestContext, start: date, end: date, reason: str) -> dict:
    rbac.authorize(ctx, "leave.submit_self")
    reason = (reason or "").strip()[:200] or "Work from home"
    if end < start:
        raise Invalid("The end date is before the start date.")
    if start < clock.today():
        raise Invalid("Ask before the day: home office cannot start in the past.")
    if (start.year, start.month) != (end.year, end.month):
        raise Invalid("One request covers days in one calendar month; send another for the next month.")
    eid = ctx.employee_id
    async with db.session() as s, s.begin():
        await s.execute(text("select id from hr.employees where id=:i for update"), {"i": eid})  # one request at a time per person (cap check)
        enabled, cap = await policy(s)
        if not enabled:
            raise Invalid("The company does not offer home office.")
        await locks.ensure_open(s, start, what="This month")
        days = await _work_days(s, eid, start, end)
        if not days:
            raise Invalid("None of these days is a work day for you.")
        p = {"e": eid, "a": start, "b": end}
        if (await s.execute(text("select 1 from hr.home_office_requests where employee_id=:e and status in ('pending','approved') "
                                 "and start_date <= :b and end_date >= :a"), p)).first():
            raise Conflict("You already asked for home office on some of these days.")
        if (await s.execute(text("select 1 from hr.leave_requests where employee_id=:e and status in ('pending','approved') "
                                 "and start_date <= :b and end_date >= :a"), p)).first():
            raise Conflict("You have leave on some of these days.")
        taken = (await s.execute(text("select coalesce(sum(days),0) from hr.home_office_requests where employee_id=:e and status in ('pending','approved') "
                                      "and date_trunc('month', start_date) = date_trunc('month', cast(:a as date))"), p)).scalar()
        if taken + len(days) > cap:
            raise Invalid(f"Home office is at most {cap} day(s) a month; you have {int(taken)} asked or approved, and this asks for {len(days)}.")
        mgr, code = (await s.execute(text("select manager_id, code from hr.employees where id=:i"), {"i": eid})).one()
        mgr = await approvals.deciding_manager(s, mgr)
        rid = (await s.execute(text("insert into hr.home_office_requests (employee_id, start_date, end_date, days, reason, status, created_at) "
                                    "values (:e,:a,:b,:n,:r,'pending',:t) returning id"), {**p, "n": len(days), "r": reason, "t": clock.now()})).scalar_one()
        req = await approvals.create(s, type_="home_office", payload={"home_office_id": rid, "employee_code": code, "start": start.isoformat(),
                                                                      "end": end.isoformat(), "days": len(days)},
                                     requested_by_id=eid, required_role="manager" if mgr else "hr_manager", approver_id=mgr)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="attendance.home_office_request", target=f"home_office:{rid}", status="ok",
                         meta={"approval_id": req.id, "days": len(days)}))
    return {"home_office_id": rid, "approval_id": req.id, "status": "pending", "days": len(days),
            "approver": "reporting manager" if mgr else "HR manager"}


async def cancel(ctx: HRRequestContext, home_office_id: int) -> dict:
    """Withdraw the signed-in user's own pending request."""
    rbac.authorize(ctx, "leave.cancel_self")
    async with db.session() as s, s.begin():
        ap = (await s.execute(text("select id from approval.requests where type='home_office' and status='pending' "
                                   "and (payload->>'home_office_id')::int=:i and requested_by_id=:e for update"),
                              {"i": home_office_id, "e": ctx.employee_id})).first()
        if ap is None:
            raise Conflict("No pending home office request with that id was found for you.")
        await approvals.close(s, await s.get(ApprovalRequest, ap[0]), "cancelled")
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="attendance.home_office_cancel", target=f"home_office:{home_office_id}",
                         status="ok", meta=None))
    return {"cancelled": True, "home_office_id": home_office_id}


async def set_policy(ctx: HRRequestContext, enabled: bool, max_days_per_month: int) -> dict:
    rbac.authorize(ctx, "leave.policy")
    if not 1 <= max_days_per_month <= MAX_CAP:
        raise Invalid(f"The monthly cap is 1 to {MAX_CAP} days.")
    async with db.session() as s, s.begin():
        await s.execute(text("insert into hr.home_office_policy (id, enabled, max_days_per_month, set_by_id, updated_at) values (1,:on,:m,:b,:t) "
                             "on conflict (id) do update set enabled=excluded.enabled, max_days_per_month=excluded.max_days_per_month, "
                             "set_by_id=excluded.set_by_id, updated_at=excluded.updated_at"),
                        {"on": enabled, "m": max_days_per_month, "b": ctx.employee_id, "t": clock.now()})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="attendance.home_office_policy", target="home_office_policy", status="ok",
                         meta={"enabled": enabled, "max_days_per_month": max_days_per_month}))
    return {"enabled": enabled, "max_days_per_month": max_days_per_month}


# ---- approval-engine handler ----------------------------------------------------------------
async def _lock(s: AsyncSession, req) -> tuple:
    p = req.payload
    row = (await s.execute(text("select h.employee_id, h.start_date, h.end_date, h.days, h.status, e.code from hr.home_office_requests h "
                                "join hr.employees e on e.id=h.employee_id where h.id=:i for update of h"), {"i": p["home_office_id"]})).first()
    if row is None:
        raise DomainError("home office request no longer exists")
    if (row[5], row[1].isoformat(), row[2].isoformat(), row[3]) != (p["employee_code"], p["start"], p["end"], p["days"]):
        raise Conflict("Home office request does not match the approved payload")
    if row[4] != "pending":
        raise Conflict(f"Home office request is already {row[4]}")
    return row


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    eid, start, end, n, *_ = await _lock(s, req)
    if approver_id == eid:
        raise NotAllowed("You cannot approve your own home office.")
    await locks.ensure_open(s, start, what="This month")
    days = await _work_days(s, eid, start, end)  # the roster may have changed since the request
    await s.execute(text("update hr.home_office_requests set status='approved', approver_id=:a, decided_at=:t where id=:i"),
                    {"a": approver_id, "t": clock.now(), "i": req.payload["home_office_id"]})
    if days:  # office punches already recorded stay; an absent mark is replaced
        await s.execute(text("insert into hr.attendance_records (employee_id, work_date, status, worked_minutes, overtime_minutes) "
                             "values (:e,:d,'home_office',:w,0) on conflict (employee_id, work_date) do update set status='home_office', "
                             "worked_minutes=excluded.worked_minutes, overtime_minutes=0 where hr.attendance_records.status='absent'"),
                        [{"e": eid, "d": d, "w": FULL_DAY_MINUTES} for d in days])
    await notifications.notify(s, eid, "attendance", "Home office approved", f"Home office {start.isoformat()} to {end.isoformat()} ({n} day(s)) was approved.",
                               f"home_office:{req.payload['home_office_id']}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    eid, start, end, *_ = await _lock(s, req)
    await s.execute(text("update hr.home_office_requests set status=:st, decided_at=:t where id=:i"),
                    {"st": status, "t": clock.now(), "i": req.payload["home_office_id"]})
    await absences.recheck(s, eid, start, end)
    if status == "rejected":
        await notifications.notify(s, eid, "attendance", "Home office rejected", f"Home office {start.isoformat()} to {end.isoformat()} was rejected.",
                                   f"home_office:{req.payload['home_office_id']}")


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    row = (await s.execute(text("select e.full_name, h.reason, h.status, h.employee_id from hr.home_office_requests h join hr.employees e on e.id=h.employee_id "
                                "where h.id=:i"), {"i": p["home_office_id"]})).first()
    if row is None:
        return {"summary": "Home office (record missing)"}
    start = date.fromisoformat(p["start"])
    taken = (await s.execute(text("select coalesce(sum(days),0) from hr.home_office_requests where employee_id=:e and status='approved' "
                                  "and date_trunc('month', start_date) = date_trunc('month', cast(:a as date))"), {"e": row[3], "a": start})).scalar()
    _, cap = await policy(s)
    return {"employee_code": p["employee_code"], "employee_name": row[0], "start": p["start"], "end": p["end"], "work_days": p["days"],
            "reason": row[1], "request_status": row[2], "approved_this_month": int(taken), "monthly_cap": cap,
            "note": "Approving records these days as full present days (no overtime)."}


approvals.register("home_office", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
