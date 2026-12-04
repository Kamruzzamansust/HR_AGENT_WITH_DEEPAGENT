"""Weekly rosters (S1). Each person has a default shift on their dated job record; a roster entry for a day overrides it with another
shift or a day off. HR (`roster.manage`) sets anyone's; a line manager (`roster.manage_team`) sets their direct reports'. A day in a month
whose payroll is handed to Finance cannot change. The attendance import reads the shift in force for each day from here (`shifts_on`):
lateness is measured from that shift's start, and time worked on a rostered day off counts as overtime. Leave still counts the company's
weekly and public holidays, not roster days off.
"""
from datetime import date, time, timedelta

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Invalid, NotAllowed
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import locks

MAX_ENTRIES = 2000
MAX_SPAN_DAYS = 31


class Entry(BaseModel):
    employee_code: str = Field(max_length=12)
    work_date: date
    shift_id: int | None = None  # with day_off false and no shift: back to the default shift
    day_off: bool = False


async def shifts_on(s: AsyncSession, employee_ids: list[int], start: date, end: date) -> dict[tuple[int, date], dict]:
    """For each person and day in [start, end]: {"shift_id", "start", "end", "day_off", "rostered"}. Roster first, then the job record."""
    shifts = {r[0]: (r[1], r[2], r[3]) for r in await s.execute(text("select id, name, start_time, end_time from hr.shifts"))}
    jobs: dict[int, list] = {}
    for r in await s.execute(text("select employee_id, valid_from, valid_to, shift_id from hr.assignments where employee_id = any(:ids) and valid_from <= :b "
                                  "and (valid_to is null or valid_to >= :a)"), {"ids": employee_ids, "a": start, "b": end}):
        jobs.setdefault(r[0], []).append(r[1:])
    current = dict((await s.execute(text("select id, shift_id from hr.employees where id = any(:ids)"), {"ids": employee_ids})).all())
    roster = {(r[0], r[1]): (r[2], r[3]) for r in await s.execute(text(
        "select employee_id, work_date, shift_id, day_off from hr.rosters where employee_id = any(:ids) and work_date between :a and :b"),
        {"ids": employee_ids, "a": start, "b": end})}
    out: dict[tuple[int, date], dict] = {}
    for eid in employee_ids:
        d = start
        while d <= end:
            default = next((sh for f, t, sh in jobs.get(eid, []) if f <= d and (t is None or t >= d)), current.get(eid))
            r = roster.get((eid, d))
            sid = (r[0] or default) if r else default
            sh = shifts.get(sid)
            out[(eid, d)] = {"shift_id": sid, "shift": sh[0] if sh else None, "start": sh[1] if sh else None, "end": sh[2] if sh else None,
                             "day_off": bool(r and r[1]), "rostered": r is not None}
            d += timedelta(days=1)
    return out


async def scope(s: AsyncSession, ctx: HRRequestContext, department_code: str | None) -> list[tuple[int, str, str]]:
    """(id, code, name) of the current people the caller may roster."""
    if rbac.can(ctx, "roster.manage"):
        where, p = ("and d.code=:d", {"d": department_code.strip().upper()}) if department_code else ("", {})
    elif rbac.can(ctx, "roster.manage_team"):
        where, p = "and e.manager_id=:me", {"me": ctx.employee_id}
    else:
        rbac.authorize(ctx, "roster.manage")  # raises: neither permission
    rows = await s.execute(text("select e.id, e.code, e.full_name from hr.employees e left join hr.departments d on d.id=e.department_id "
                                f"where e.status = any(array['active','probation']) {where} order by e.code"), p)
    return [tuple(r) for r in rows]


def _fmt(t: time | None) -> str | None:
    return t.strftime("%H:%M") if t else None


async def week(ctx: HRRequestContext, start: date, department_code: str | None = None, days: int = 7) -> dict:
    if not 1 <= days <= MAX_SPAN_DAYS:
        raise Invalid(f"Show 1 to {MAX_SPAN_DAYS} days.")
    end = start + timedelta(days=days - 1)
    async with db.session() as s:
        people = await scope(s, ctx, department_code)
        on = await shifts_on(s, [p[0] for p in people], start, end) if people else {}
        closed = await locks.closed_months(s, start, end)
        shifts = [{"id": r[0], "name": r[1], "start": _fmt(r[2]), "end": _fmt(r[3])} for r in await s.execute(text("select id, name, start_time, end_time from hr.shifts order by start_time"))]
    dates = [start + timedelta(days=i) for i in range(days)]
    return {"start": start.isoformat(), "end": end.isoformat(), "dates": [d.isoformat() for d in dates], "shifts": shifts,
            "closed_months": [f"{y}-{m:02d}" for y, m in closed],
            "people": [{"employee_code": code, "employee_name": name,
                        "days": [{"date": d.isoformat(), **{k: v for k, v in on[(eid, d)].items() if k not in ("start", "end")}} for d in dates]}
                       for eid, code, name in people]}


async def mine(ctx: HRRequestContext, start: date) -> dict:
    rbac.authorize(ctx, "attendance.read_self")
    end = start + timedelta(days=6)
    async with db.session() as s:
        on = await shifts_on(s, [ctx.employee_id], start, end)
    return {"start": start.isoformat(), "days": [{"date": d.isoformat(), "shift": v["shift"], "start": _fmt(v["start"]), "end": _fmt(v["end"]), "day_off": v["day_off"]}
                                                 for (_, d), v in sorted(on.items(), key=lambda x: x[0][1])]}


async def save(ctx: HRRequestContext, entries: list[Entry]) -> dict:
    """Set roster days. A shift or a day off overrides the default; neither clears the override."""
    if not entries:
        raise Invalid("Nothing to save.")
    if len(entries) > MAX_ENTRIES:
        raise Invalid(f"At most {MAX_ENTRIES} entries at once.")
    first, last = min(e.work_date for e in entries), max(e.work_date for e in entries)
    if (last - first).days >= MAX_SPAN_DAYS:
        raise Invalid(f"Save at most {MAX_SPAN_DAYS} days at once.")
    if len({(e.employee_code.strip().upper(), e.work_date) for e in entries}) != len(entries):
        raise Invalid("The same person and day appear twice.")
    if any(e.day_off and e.shift_id for e in entries):
        raise Invalid("A day is either a shift or a day off.")
    async with db.session() as s, s.begin():
        allowed = {code: eid for eid, code, _ in await scope(s, ctx, None)}
        unknown = sorted({e.employee_code.strip().upper() for e in entries} - set(allowed))
        if unknown:
            raise NotAllowed(f"You cannot set the roster of {', '.join(unknown[:10])}.")
        valid = {r[0] for r in await s.execute(text("select id from hr.shifts"))}
        if any(e.shift_id and e.shift_id not in valid for e in entries):
            raise Invalid("Unknown shift.")
        await locks.ensure_open(s, first, last, what="This roster")
        now, set_, cleared = clock.now(), [], []
        for e in entries:
            eid = allowed[e.employee_code.strip().upper()]
            (set_ if (e.shift_id or e.day_off) else cleared).append({"e": eid, "d": e.work_date, "s": e.shift_id, "o": e.day_off, "b": ctx.employee_id, "n": now})
        if set_:
            await s.execute(text("insert into hr.rosters (employee_id, work_date, shift_id, day_off, set_by_id, updated_at) values (:e,:d,:s,:o,:b,:n) "
                                 "on conflict (employee_id, work_date) do update set shift_id=excluded.shift_id, day_off=excluded.day_off, "
                                 "set_by_id=excluded.set_by_id, updated_at=excluded.updated_at"), set_)
        for x in cleared:
            await s.execute(text("delete from hr.rosters where employee_id=:e and work_date=:d"), x)
        people = sorted({x["e"] for x in set_ + cleared})
        await notifications.notify_many(s, [p for p in people if p != ctx.employee_id], "attendance", "Your roster changed",
                                        f"Your shifts between {first.isoformat()} and {last.isoformat()} were updated. See My attendance.", None)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="roster.save", target=f"{first.isoformat()}..{last.isoformat()}", status="ok",
                         meta={"people": len(people), "set": len(set_), "cleared": len(cleared)}))
    return {"saved": len(set_), "cleared": len(cleared), "people": len(people)}
