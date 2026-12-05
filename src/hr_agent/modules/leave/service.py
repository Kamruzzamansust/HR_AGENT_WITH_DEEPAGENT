"""Leave service: validation, submission, cancellation and the approval-engine handler (Leave Policy v2.0).

All rules live here, in code. The agent's tools are thin wrappers, and `submit` re-validates everything, so a model that skips
or misreads the validation step still cannot create an invalid request.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, DomainError, Invalid
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.attendance import absences
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.leave import balances as leave_balances
from hr_agent.modules.leave import credits
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import locks

TEAM_CAP = 0.30  # Leave Policy §Approval: at most 30% of a team on leave on one working day
CASUAL_NOTICE_WORKDAYS = 1
ANNUAL_NOTICE_DAYS = 7
SICK_CERT_AFTER_DAYS = 3
UNPAID_EXCEPTION_AFTER_DAYS = 3
LEAVE_TYPES = ("annual", "casual", "sick", "maternity", "paternity", "unpaid", "compensatory")
MAX_SPAN_DAYS = 400
HALF_DAY_TYPES = ("annual", "casual", "sick")  # paid types with a yearly balance; a half day off without leave is a half-day absence


def counted_days(start: date, end: date, leave_type: str, holidays: set[date]) -> list[date]:
    """Days charged against the balance. Weekly and public holidays are not counted (except maternity: calendar days)."""
    span = [start + timedelta(i) for i in range((end - start).days + 1)]
    return span if leave_type == "maternity" else [d for d in span if clock.is_work_day(d, holidays)]


async def _holidays(s: AsyncSession, start: date, end: date) -> set[date]:
    rows = await s.execute(text("select holiday_date from hr.holidays where holiday_date between :a and :b"), {"a": start, "b": end})
    return {r[0] for r in rows}


async def end_for_days(s: AsyncSession, start: date, days: int, leave_type: str) -> date:
    """Last calendar day of a leave that charges `days` counted days from `start`."""
    if not 1 <= days <= 200:
        raise ValueError("days must be between 1 and 200")
    hol = await _holidays(s, start, start + timedelta(days * 3 + 30))
    d, n = start, 0
    while True:
        if leave_type == "maternity" or clock.is_work_day(d, hol):
            n += 1
            if n == days:
                return d
        d += timedelta(1)


def fmt(days: float) -> str:
    return f"{days:g}"


async def validate(s: AsyncSession, employee_id: int, leave_type: str, start: date, end: date, half_day: bool = False) -> dict:
    """Check a request against policy. Never writes. `errors` block submission; `exception` routes it to the HR manager."""
    errors: list[str] = []
    warnings: list[str] = []
    exception: list[str] = []
    out = {"ok": False, "errors": errors, "warnings": warnings, "exception_reasons": exception, "days": 0, "available": None,
           "leave_type": leave_type, "start_date": start.isoformat(), "end_date": end.isoformat(), "approver": None, "half_day": half_day}
    pol = (await s.execute(text("select annual_quota, requires_document, gender from hr.leave_policies where leave_type=:t"), {"t": leave_type})).first()
    emp = (await s.execute(text("select gender, manager_id from hr.employees where id=:i"), {"i": employee_id})).first()
    if pol is None or emp is None:
        errors.append(f"Unknown leave type '{leave_type}'.")
        return out
    quota, needs_doc, gender_rule = pol
    gender, manager_id = emp
    t = clock.today()
    if end < start:
        errors.append("End date is before the start date.")
        return out
    if (end - start).days > MAX_SPAN_DAYS:
        errors.append("Leave period is too long.")
        return out
    if half_day and (leave_type not in HALF_DAY_TYPES or start != end):
        errors.append("A half-day request is for one day of annual, casual or sick leave.")
        return out
    if start.year != end.year:
        errors.append("A request cannot span two calendar years. Submit one request per year.")
        return out
    if gender_rule and gender_rule != gender:
        errors.append(f"{leave_type.title()} leave is not available for this employee.")
        return out
    if start < t:
        errors.append("Start date is in the past. Backdated leave must go through HR.")
    closed = await locks.closed_months(s, start, end)
    if closed:
        errors.append(locks.message("This leave", closed))
    hol = await _holidays(s, start, end)
    days = counted_days(start, end, leave_type, hol)
    n = 0.5 if half_day and days else len(days)
    out["days"] = n
    if not days:
        errors.append("The selected dates fall only on weekly holidays or public holidays, so no leave day would be used.")
        return out
    # notice rules (Leave Policy: Applying for leave)
    if start >= t:
        if leave_type == "casual":
            hol_notice = await _holidays(s, t, start)
            notice = sum(1 for i in range((start - t).days) if clock.is_work_day(t + timedelta(i), hol_notice))
            if notice < CASUAL_NOTICE_WORKDAYS:
                errors.append("Casual leave needs at least 1 working day notice.")
        elif leave_type == "annual" and (start - t).days < ANNUAL_NOTICE_DAYS:
            errors.append(f"Annual leave needs at least {ANNUAL_NOTICE_DAYS} days notice.")
    # overlap with the employee's own pending or approved leave
    clash = (await s.execute(text("select start_date, end_date from hr.leave_requests where employee_id=:e and status in ('pending','approved') "
                                  "and start_date <= :b and end_date >= :a limit 1"), {"e": employee_id, "a": start, "b": end})).first()
    if clash:
        errors.append(f"Overlaps an existing leave request ({clash[0].isoformat()} to {clash[1].isoformat()}).")
    # balance
    if quota is not None:
        bal = (await s.execute(text("select entitled, used, pending from hr.leave_balances where employee_id=:e and leave_type=:t and year=:y"),
                               {"e": employee_id, "t": leave_type, "y": start.year})).first()
        if bal is None:
            errors.append(f"No {leave_type} leave balance exists for {start.year}.")
        else:
            out["available"] = bal[0] - bal[1] - bal[2]
            if n > out["available"]:
                exception.append(f"Requested {fmt(n)} days but only {fmt(out['available'])} available.")
    elif leave_type == credits.COMP:  # earned days, not a yearly balance; never an exception: there is nothing to lend
        out["available"] = await credits.available_for(s, employee_id, start, end)
        if n > out["available"]:
            errors.append(f"You have {out['available']} compensatory day(s) usable for these dates (earned before the leave starts and not lapsing before it ends).")
    elif leave_type == "unpaid" and len(days) > UNPAID_EXCEPTION_AFTER_DAYS:
        exception.append(f"Unpaid leave beyond {UNPAID_EXCEPTION_AFTER_DAYS} days.")
    if leave_type == "unpaid":
        warnings.append("Unpaid days are deducted from salary at gross salary divided by 30 per day.")
    if needs_doc and len(days) > SICK_CERT_AFTER_DAYS:
        warnings.append(f"A medical certificate is required for sick leave over {SICK_CERT_AFTER_DAYS} consecutive days; give it to HR.")
    if manager_id:
        warnings += await _team_cap_warnings(s, employee_id, manager_id, days)
    out["approver"] = "HR manager" if exception or not manager_id else "reporting manager"
    out["ok"] = not errors
    return out


async def _team_cap_warnings(s: AsyncSession, employee_id: int, manager_id: int, days: list[date]) -> list[str]:
    team = (await s.execute(text("select count(*) from hr.employees where manager_id=:m and status in ('active','probation')"), {"m": manager_id})).scalar_one()
    if team < 2:
        return []
    rows = (await s.execute(text("select employee_id, start_date, end_date from hr.leave_requests where status in ('pending','approved') and employee_id<>:e "
                                 "and employee_id in (select id from hr.employees where manager_id=:m) and start_date <= :b and end_date >= :a"),
                            {"e": employee_id, "m": manager_id, "a": days[0], "b": days[-1]})).all()
    over = [d for d in days if (len({r[0] for r in rows if r[1] <= d <= r[2]}) + 1) / team > TEAM_CAP]
    if not over:
        return []
    shown = ", ".join(d.isoformat() for d in over[:5]) + (" ..." if len(over) > 5 else "")
    return [f"On {shown} more than {int(TEAM_CAP * 100)}% of the team would be on leave; the manager must resolve this."]


async def balances(ctx: HRRequestContext, year: int | None = None) -> list[dict]:
    """The caller's own balances per leave type."""
    rbac.authorize(ctx, "leave.read_self")
    employee_id, y = ctx.employee_id, year or clock.today().year
    await leave_balances.ensure_now(employee_id, y)  # a new hire, or a new year, gets its rows on first view
    async with db.session() as s:
        rows = (await s.execute(text("select b.leave_type, b.entitled, b.used, b.pending from hr.leave_balances b where b.employee_id=:e and b.year=:y order by 1"),
                                {"e": employee_id, "y": y})).all()
        comp = await credits.summary(s, employee_id) if y == clock.today().year else None
    out = [{"leave_type": r[0], "year": y, "entitled": r[1], "used": r[2], "pending_or_upcoming": r[3], "available": r[1] - r[2] - r[3]} for r in rows]
    return out + ([comp] if comp else [])


async def my_requests(ctx: HRRequestContext, limit: int = 10) -> list[dict]:
    """The caller's own most recent requests."""
    rbac.authorize(ctx, "leave.read_self")
    async with db.session() as s:
        rows = (await s.execute(text("select id, leave_type, start_date, end_date, days, status, created_at, half_day from hr.leave_requests where employee_id=:e "
                                     "order by created_at desc, id desc limit :n"), {"e": ctx.employee_id, "n": max(1, min(limit, 50))})).all()
    return [{"id": r[0], "leave_type": r[1], "start_date": r[2].isoformat(), "end_date": r[3].isoformat(), "days": r[4], "status": r[5], "half_day": r[7]} for r in rows]


TEAM_CALENDAR_MAX_DAYS = 62


async def team_calendar(ctx: HRRequestContext, start: date, end: date) -> list[dict]:
    """Who is away (approved or pending) between two dates. Managers see their direct reports; HR sees everyone.
    The leave type is not shown: "sick" would be health data, and "away" is all a colleague needs to plan."""
    rbac.authorize(ctx, "leave.read_team")
    if end < start or (end - start).days > TEAM_CALENDAR_MAX_DAYS:
        raise Invalid(f"Pick a range of at most {TEAM_CALENDAR_MAX_DAYS} days.")
    scope, params = ("", {}) if rbac.can(ctx, "leave.read_all") else ("and e.manager_id=:me ", {"me": ctx.employee_id})
    async with db.session() as s:
        rows = (await s.execute(text("select e.code, e.full_name, r.start_date, r.end_date, r.status from hr.leave_requests r join hr.employees e on e.id=r.employee_id "
                                     "where r.status in ('pending','approved') and r.start_date <= :b and r.end_date >= :a " + scope +
                                     "order by r.start_date, e.full_name limit 500"), {"a": start, "b": end, **params})).all()
    return [{"employee_code": r[0], "employee_name": r[1], "start_date": r[2].isoformat(), "end_date": r[3].isoformat(), "status": r[4]} for r in rows]


async def check(ctx: HRRequestContext, leave_type: str, start: date, end: date | None = None, days: int | None = None, half_day: bool = False) -> dict:
    """Validate for the signed-in user. Give either `end` or `days` (counted days from `start`); a half day is one day (`end` = `start`)."""
    rbac.authorize(ctx, "leave.read_self")
    if half_day:
        end, days = start, None
    if (end is None) == (days is None):
        raise ValueError("give exactly one of end date or number of days")
    await leave_balances.ensure_now(ctx.employee_id, start.year)
    async with db.session() as s:
        if end is None:
            end = await end_for_days(s, start, days, leave_type)
        return await validate(s, ctx.employee_id, leave_type, start, end, half_day)


async def submit(ctx: HRRequestContext, leave_type: str, start: date, end: date, reason: str | None, half_day: bool = False) -> dict:
    """Create a pending leave request and its approval request in one transaction. Re-validates; the caller's earlier check is not trusted."""
    rbac.authorize(ctx, "leave.submit_self")
    # data minimisation: no free-text reason is stored for sick leave (health data)
    reason = "Sick leave" if leave_type == "sick" else ((reason or "").strip()[:200] or "Leave")
    async with db.session() as s, s.begin():
        await s.execute(text("select id from hr.employees where id=:i for update"), {"i": ctx.employee_id})  # serialises this employee's submissions
        await leave_balances.ensure(s, ctx.employee_id, start.year)
        v = await validate(s, ctx.employee_id, leave_type, start, end, half_day)
        if not v["ok"]:
            return {"submitted": False, **v}
        mgr, code = (await s.execute(text("select manager_id, code from hr.employees where id=:i"), {"i": ctx.employee_id})).one()
        exception = bool(v["exception_reasons"])
        role = "hr_manager" if exception or not mgr else "manager"
        lr_id = (await s.execute(text("insert into hr.leave_requests (employee_id, leave_type, start_date, end_date, days, half_day, reason, status, approver_id, created_at) "
                                      "values (:e,:t,:a,:b,:d,:h,:r,'pending',:m,:now) returning id"),
                                 {"e": ctx.employee_id, "t": leave_type, "a": start, "b": end, "d": v["days"], "h": half_day, "r": reason, "m": mgr if role == "manager" else None,
                                  "now": clock.now()})).scalar_one()
        payload = {"leave_request_id": lr_id, "employee_code": code, "leave_type": leave_type, "start": start.isoformat(),
                   "end": end.isoformat(), "days": v["days"], **({"half_day": True} if half_day else {})}
        req = await approvals.create(s, type_="leave_request", payload=payload, requested_by_id=ctx.employee_id, required_role=role,
                                     approver_id=mgr if role == "manager" else None)
        await s.execute(text("update hr.leave_balances set pending = pending + :d where employee_id=:e and leave_type=:t and year=:y"),  # unpaid has no row
                        {"d": v["days"], "e": ctx.employee_id, "t": leave_type, "y": start.year})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="leave.submit", target=f"leave_request:{lr_id}", status="ok",
                         meta={"approval_id": req.id, "days": v["days"], "exception": exception}))
    return {"submitted": True, "leave_request_id": lr_id, "approval_id": req.id, "days": v["days"], "status": "pending",
            "approver": v["approver"], "exception_reasons": v["exception_reasons"], "warnings": v["warnings"]}


async def cancel(ctx: HRRequestContext, leave_request_id: int) -> dict:
    """Withdraw the signed-in user's own *pending* request. Approved leave cannot be cancelled here."""
    rbac.authorize(ctx, "leave.cancel_self")
    async with db.session() as s, s.begin():
        # lock order matches approvals.decide (approval row first), so a concurrent decision cannot interleave
        ap = (await s.execute(text("select id from approval.requests where type='leave_request' and status='pending' "
                                   "and (payload->>'leave_request_id')::int=:i and requested_by_id=:e for update"),
                              {"i": leave_request_id, "e": ctx.employee_id})).first()
        if ap is None:
            return {"cancelled": False, "reason": "No pending leave request with that id was found for you. Approved or decided requests cannot be cancelled here."}
        req = await s.get(ApprovalRequest, ap[0])
        await approvals.close(s, req, "cancelled")
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="leave.cancel", target=f"leave_request:{leave_request_id}", status="ok", meta=None))
    return {"cancelled": True, "leave_request_id": leave_request_id}


# ---- approval-engine handler ----------------------------------------------------------------
async def _lock_request(s: AsyncSession, req) -> dict:
    p = req.payload
    row = (await s.execute(text("select r.employee_id, r.leave_type, r.start_date, r.end_date, r.days, r.status, e.code, r.half_day from hr.leave_requests r "
                                "join hr.employees e on e.id=r.employee_id where r.id=:i for update of r"), {"i": p["leave_request_id"]})).first()
    if row is None:
        raise DomainError("leave request no longer exists")
    same = (row[6], row[1], row[2].isoformat(), row[3].isoformat(), row[4]) == (p["employee_code"], p["leave_type"], p["start"], p["end"], p["days"])
    if not same:
        raise Conflict("Leave request does not match the approved payload")  # row edited after submission
    if row[5] != "pending":
        raise Conflict(f"Leave request is already {row[5]}")
    return {**dict(zip(("employee_id", "leave_type", "start", "end", "days"), row[:5])), "half_day": row[7]}


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    lr = await _lock_request(s, req)
    start, end = lr["start"], lr["end"]
    await locks.ensure_open(s, start, end, "This leave")
    hol = await _holidays(s, start, end)
    await s.execute(text("update hr.leave_requests set status='approved', approver_id=:a, decided_at=:n where id=:i"),
                    {"a": approver_id, "n": clock.now(), "i": req.payload["leave_request_id"]})
    # Leave Policy §Records: approved leave updates the attendance record. The balance already holds these days as
    # pending/upcoming (set at submission); they become 'used' as dates pass, which never changes `available`.
    rows = [{"e": lr["employee_id"], "d": d} for d in counted_days(start, end, lr["leave_type"], hol)]
    if lr["half_day"]:  # the other half is worked: keep the check-in; no check-in yet is half_leave until the day is over (`attendance/absences.py`)
        await s.execute(text("insert into hr.attendance_records (employee_id, work_date, status, worked_minutes, overtime_minutes) values (:e,:d,'half_leave',0,0) "
                             "on conflict (employee_id, work_date) do update set status=case when hr.attendance_records.check_in is null "
                             "and hr.attendance_records.work_date < :t then 'half_absent' else 'half_leave' end"), [{**r, "t": clock.today()} for r in rows])
        rows = []
    if rows:
        await s.execute(text("insert into hr.attendance_records (employee_id, work_date, status, worked_minutes, overtime_minutes) values (:e,:d,'leave',0,0) "
                             "on conflict (employee_id, work_date) do update set status='leave', check_in=null, check_out=null, worked_minutes=0, overtime_minutes=0"), rows)
    await notifications.notify(s, lr["employee_id"], "leave_decision", "Leave request approved", f"Your {lr['leave_type']} leave {start.isoformat()} to {end.isoformat()} ({fmt(lr['days'])} days) was approved.",
                               f"leave_request:{req.payload['leave_request_id']}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    lr = await _lock_request(s, req)
    await s.execute(text("update hr.leave_requests set status=:st, decided_at=:n where id=:i"),
                    {"st": "rejected" if status == "rejected" else "cancelled", "n": clock.now(), "i": req.payload["leave_request_id"]})
    await s.execute(text("update hr.leave_balances set pending = greatest(pending - :d, 0) where employee_id=:e and leave_type=:t and year=:y"),
                    {"d": lr["days"], "e": lr["employee_id"], "t": lr["leave_type"], "y": lr["start"].year})
    await absences.recheck(s, lr["employee_id"], lr["start"], lr["end"])  # past days the request covered: absent if nothing else explains them
    if status != "cancelled":  # the employee cancelled it themselves
        await notifications.notify(s, lr["employee_id"], "leave_decision", f"Leave request {status}", f"Your {lr['leave_type']} leave {lr['start'].isoformat()} to {lr['end'].isoformat()} was {status}.",
                                   f"leave_request:{req.payload['leave_request_id']}")


async def _describe(s: AsyncSession, req) -> dict:
    """What the approver sees. Sick-leave reasons are never shown (health data); names and dates are enough to decide."""
    p = req.payload
    row = (await s.execute(text("select e.code, e.full_name, d.name, r.reason, r.status, r.employee_id from hr.leave_requests r join hr.employees e on e.id=r.employee_id "
                                "left join hr.departments d on d.id=e.department_id where r.id=:i"), {"i": p["leave_request_id"]})).first()
    if row is None:
        return {"summary": "Leave request (record missing)"}
    out = {"employee_code": row[0], "employee_name": row[1], "department": row[2], "leave_type": p["leave_type"], "start_date": p["start"],
           "end_date": p["end"], "days": p["days"], "reason": None if p["leave_type"] == "sick" else row[3], "leave_status": row[4]}
    start, end = date.fromisoformat(p["start"]), date.fromisoformat(p["end"])
    bal = (await s.execute(text("select entitled, used, pending from hr.leave_balances where employee_id=:e and leave_type=:t and year=:y"),
                           {"e": row[5], "t": p["leave_type"], "y": start.year})).first()
    if bal:
        out["balance_available_after_this_request"] = bal[0] - bal[1] - bal[2]  # `pending` already includes this request
    mgr = (await s.execute(text("select manager_id from hr.employees where id=:i"), {"i": row[5]})).scalar_one()
    if mgr:
        hol = await _holidays(s, start, end)
        out["team_warnings"] = await _team_cap_warnings(s, row[5], mgr, counted_days(start, end, p["leave_type"], hol) or [start])
    return out


approvals.register("leave_request", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))


BALANCE_COLUMNS = ("employee_code", "full_name", "department", "leave_type", "days_entitled", "days_used", "days_pending", "days_balance")


async def balances_report(ctx: HRRequestContext, year: int) -> dict:
    """Leave still owed per person (report library, S5): current staff, one line per leave type, for HR (`leave.read_all`). Audited."""
    rbac.authorize(ctx, "leave.read_all")
    async with db.session() as s, s.begin():
        rows = (await s.execute(text(
            "select e.code, e.full_name, d.name, b.leave_type, b.entitled + coalesce(b.carried_forward, 0), b.used, b.pending, "
            "b.entitled + coalesce(b.carried_forward, 0) - b.used - b.pending from hr.leave_balances b join hr.employees e on e.id=b.employee_id "
            "left join hr.departments d on d.id=e.department_id where b.year=:y and e.status in ('active','probation') order by e.code, b.leave_type"),
            {"y": year})).all()
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="leave.balances_report", target=f"year:{year}", status="ok", meta={"rows": len(rows)}))
    return {"columns": list(BALANCE_COLUMNS), "rows": [list(r) for r in rows]}
