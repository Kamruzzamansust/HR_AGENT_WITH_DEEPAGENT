"""Effective-dated job history (S1): department, designation, manager, default shift and work location over time, in `hr.assignments`.

`record` is the only writer. A change takes effect on a date: the row in force then is closed the day before and a new one starts.
Changes are recorded in date order (a change before one already scheduled is refused), and never in a month whose payroll is handed
to Finance. `hr.employees` keeps today's values for every other screen: a past or same-day change updates it at once, a future one
when its day comes (`apply_due`, run daily at 00:05 by the worker: `hr.apply_job_changes`).

`as_of` and `org_as_of` answer "who reported to whom, in which job, on what pay, on a date" from one source. Pay is shown only to
people who may read pay, and those reads are audited like the salary screen.
"""
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.payroll import locks

FIELDS = ("department_id", "designation_id", "manager_id", "shift_id", "work_location")
REASONS = ("join", "transfer", "promotion", "demotion", "correction", "shift_change", "backfill")  # demotion: a disciplinary decision


async def start(s: AsyncSession, employee_id: int, join_date: date, values: dict) -> None:
    """The first row, from the join date (a new employee)."""
    await s.execute(text(f"insert into hr.assignments (employee_id, valid_from, {', '.join(FIELDS)}, reason, created_at) "
                         f"values (:e, :d, {', '.join(':' + f for f in FIELDS)}, 'join', :n)"),
                    {"e": employee_id, "d": join_date, "n": clock.now(), **{f: values.get(f) for f in FIELDS}})


async def record(s: AsyncSession, employee_id: int, effective: date, reason: str, changes: dict) -> bool:
    """Apply `changes` (a subset of FIELDS) from `effective`. Returns False when nothing changes. Call inside the caller's transaction."""
    assert reason in REASONS and changes and set(changes) <= set(FIELDS), (reason, changes)
    await s.execute(text("select id from hr.employees where id=:e for update"), {"e": employee_id})
    await locks.ensure_open(s, effective, what=f"A {reason.replace('_', ' ')} effective {effective.isoformat()}")
    sql = text(f"select id, valid_from, {', '.join(FIELDS)} from hr.assignments where employee_id=:e and valid_from <= :d order by valid_from desc limit 1 for update")
    cur = (await s.execute(sql, {"e": employee_id, "d": effective})).mappings().first()
    if cur is None and not (await s.execute(text("select 1 from hr.assignments where employee_id=:e"), {"e": employee_id})).first():
        e = (await s.execute(text(f"select join_date, {', '.join(FIELDS)} from hr.employees where id=:e"), {"e": employee_id})).mappings().one()
        await start(s, employee_id, e["join_date"], dict(e))  # a record made outside `directory.insert`: start from today's values
        cur = (await s.execute(sql, {"e": employee_id, "d": effective})).mappings().first()
    if cur is None:
        raise Invalid(f"{effective.isoformat()} is before this person's job record starts.")
    later = (await s.execute(text("select valid_from from hr.assignments where employee_id=:e and valid_from > :d order by valid_from limit 1"),
                             {"e": employee_id, "d": effective})).scalar()
    if later:
        raise Conflict(f"A change effective {later.isoformat()} is already scheduled for this person. Record changes in date order.")
    new = {**{f: cur[f] for f in FIELDS}, **changes}
    if all(new[f] == cur[f] for f in FIELDS):
        return False
    if cur["valid_from"] == effective:
        await s.execute(text(f"update hr.assignments set {', '.join(f'{f}=:{f}' for f in FIELDS)}, reason=:r where id=:i"), {**new, "r": reason, "i": cur["id"]})
    else:
        await s.execute(text("update hr.assignments set valid_to=:t where id=:i"), {"t": effective - timedelta(days=1), "i": cur["id"]})
        await s.execute(text(f"insert into hr.assignments (employee_id, valid_from, {', '.join(FIELDS)}, reason, created_at) "
                             f"values (:e, :d, {', '.join(':' + f for f in FIELDS)}, :r, :n)"),
                        {"e": employee_id, "d": effective, "r": reason, "n": clock.now(), **new})
    join = (await s.execute(text("select join_date from hr.employees where id=:e"), {"e": employee_id})).scalar()
    if effective <= max(clock.today(), join):  # in force today, or (someone not yet joined) on their first day
        await s.execute(text(f"update hr.employees set {', '.join(f'{f}=:{f}' for f in FIELDS)} where id=:e"), {**new, "e": employee_id})
    return True


APPLY_DUE = text(  # copy the row in force on :t into hr.employees where they differ (future-dated changes whose day has come)
    f"update hr.employees e set {', '.join(f'{f}=a.{f}' for f in FIELDS)} from hr.assignments a where a.employee_id=e.id and a.valid_from <= :t "
    "and (a.valid_to is null or a.valid_to >= :t) and (" + " or ".join(f"e.{f} is distinct from a.{f}" for f in FIELDS) + ") returning e.id")


async def apply_due(s: AsyncSession, today: date | None = None) -> int:
    return len((await s.execute(APPLY_DUE, {"t": today or clock.today()})).all())


def backfill(conn) -> int:
    """Job records for employees without any (sync connection; the seed and migration 0031 use the same steps). Department and designation
    come from the promotion and transfer events in `hr.employment_history`; manager, shift and location were never kept, so the current
    ones are used for the whole time."""
    emps = conn.execute(text(f"select id, join_date, {', '.join(FIELDS)} from hr.employees where id not in (select employee_id from hr.assignments)")).mappings().all()
    events = defaultdict(list)
    for r in conn.execute(text("select employee_id, effective_date, event_type, from_designation_id, from_department_id from hr.employment_history "
                               "where event_type in ('promotion','transfer') order by employee_id, effective_date desc, id desc")):
        events[r[0]].append(r)
    now, rows = clock.now(), []
    for e in emps:
        cur, end, segs = {f: e[f] for f in FIELDS}, None, []
        for _, eff, kind, from_desig, from_dept in events[e["id"]]:
            if eff <= e["join_date"]:
                continue
            if not segs or segs[-1]["valid_from"] != eff:  # two events on one day: one record from that day
                segs.append({**cur, "valid_from": eff, "valid_to": end, "reason": kind})
                end = eff - timedelta(days=1)
            cur = {**cur, **({"designation_id": from_desig} if from_desig else {}), **({"department_id": from_dept} if from_dept else {})}
        segs.append({**cur, "valid_from": e["join_date"], "valid_to": end, "reason": "join"})
        rows += [{**x, "employee_id": e["id"], "created_at": now} for x in segs]
    if rows:
        conn.execute(text(f"insert into hr.assignments (employee_id, valid_from, valid_to, {', '.join(FIELDS)}, reason, created_at) "
                          f"values (:employee_id, :valid_from, :valid_to, {', '.join(':' + f for f in FIELDS)}, :reason, :created_at)"), rows)
    return len(rows)


# ---- reads -------------------------------------------------------------------------------------------------------------------------------
_AS_OF = ("select e.id, e.code, e.full_name, e.join_date, e.exit_date, d.code dept_code, d.name dept, g.title designation, m.code manager_code, "
          "m.full_name manager, sh.name shift, a.work_location, a.valid_from, a.reason from hr.assignments a join hr.employees e on e.id=a.employee_id "
          "left join hr.departments d on d.id=a.department_id left join hr.designations g on g.id=a.designation_id "
          "left join hr.employees m on m.id=a.manager_id left join hr.shifts sh on sh.id=a.shift_id "
          "where a.valid_from <= :day and (a.valid_to is null or a.valid_to >= :day) and e.join_date <= :day and (e.exit_date is null or e.exit_date >= :day) ")


async def _pay(s: AsyncSession, ids: list[int], day: date) -> dict[int, int]:
    return dict((await s.execute(text("select distinct on (employee_id) employee_id, new_gross from hr.salary_history where effective_date <= :d "
                                      "and employee_id = any(:ids) order by employee_id, effective_date desc, id desc"), {"d": day, "ids": ids})).all())


def _row(r, pay: dict[int, int] | None) -> dict:
    out = {"employee_code": r["code"], "full_name": r["full_name"], "department_code": r["dept_code"], "department": r["dept"], "designation": r["designation"],
           "manager_code": r["manager_code"], "manager": r["manager"], "shift": r["shift"], "work_location": r["work_location"],
           "since": r["valid_from"].isoformat(), "change": r["reason"]}
    if pay is not None:
        out["gross"] = pay.get(r["id"])
    return out


async def _policy_version(s: AsyncSession, day: date) -> int | None:
    return (await s.execute(text("select max(version) from hr.pay_policies where created_at < :d"), {"d": day + timedelta(days=1)})).scalar()


async def as_of(ctx: HRRequestContext, code: str, day: date) -> dict:
    """One person's job (and pay, for those who may read it) on a date. HR reads anyone; a person reads their own."""
    code = (code or "").strip().upper()
    async with db.session() as s, s.begin():
        own = (await s.execute(text("select code from hr.employees where id=:i"), {"i": ctx.employee_id})).scalar() == code
        if not own:
            rbac.authorize(ctx, "employee.read_all")
        if (await s.execute(text("select 1 from hr.employees where code=:c"), {"c": code})).first() is None:
            raise NotFound(f"No employee {code}.")
        r = (await s.execute(text(_AS_OF + "and e.code=:c"), {"day": day, "c": code})).mappings().first()
        if r is None:
            return {"employee_code": code, "date": day.isoformat(), "employed": False, "note": "Not employed on that date."}
        see_pay = own or rbac.can(ctx, "compensation.read")
        pay = await _pay(s, [r["id"]], day) if see_pay else None
        if see_pay and not own:
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="compensation.read", target=f"employee:{r['id']}", status="ok", meta={"as_of": day.isoformat()}))
        version = await _policy_version(s, day)
    return {"date": day.isoformat(), "employed": True, **_row(r, pay), "pay_policy_version": version}


async def org_as_of(ctx: HRRequestContext, day: date, manager_code: str | None = None) -> dict:
    """Everyone employed on a date with their manager then (the org chart of that day), optionally only one manager's direct reports."""
    rbac.authorize(ctx, "employee.read_all")
    where, params = "", {"day": day}
    if manager_code:
        where, params["m"] = "and m.code=:m ", manager_code.strip().upper()
    async with db.session() as s, s.begin():
        rows = (await s.execute(text(_AS_OF + where + "order by e.code"), params)).mappings().all()
        see_pay = rbac.can(ctx, "compensation.read")
        pay = await _pay(s, [r["id"] for r in rows], day) if see_pay else None
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="employee.org_as_of", target=day.isoformat(), status="ok",
                         meta={"people": len(rows), "with_pay": see_pay, "manager": manager_code}))
        version = await _policy_version(s, day)
    return {"date": day.isoformat(), "people": [_row(r, pay) for r in rows], "pay_policy_version": version,
            "note": "From the effective-dated job and salary history." + ("" if see_pay else " Pay is not shown to your role.")}


async def timeline(ctx: HRRequestContext, code: str) -> list[dict]:
    """Every job record of a person, oldest first (HR)."""
    rbac.authorize(ctx, "employee.read_all")
    async with db.session() as s:
        rows = (await s.execute(text(
            "select a.valid_from, a.valid_to, d.name, g.title, m.code, m.full_name, sh.name, a.work_location, a.reason from hr.assignments a "
            "join hr.employees e on e.id=a.employee_id left join hr.departments d on d.id=a.department_id left join hr.designations g on g.id=a.designation_id "
            "left join hr.employees m on m.id=a.manager_id left join hr.shifts sh on sh.id=a.shift_id where e.code=:c order by a.valid_from"),
            {"c": (code or "").strip().upper()})).all()
    keys = ("valid_from", "valid_to", "department", "designation", "manager_code", "manager", "shift", "work_location", "change")
    return [{**dict(zip(keys, r)), "valid_from": r[0].isoformat(), "valid_to": r[1].isoformat() if r[1] else None} for r in rows]
