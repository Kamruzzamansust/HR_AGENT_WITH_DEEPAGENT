"""Master data: departments, designations, shifts, holidays and the skills list (vacancies and CV screening use its exact names). Everyone reads them; only `masterdata.manage` (HR manager) changes them.

Nothing here deletes a department, designation or shift: people and history point at them. A holiday may be removed only before it happens,
because past attendance and leave were counted with it.
"""
from datetime import date, time, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent


def _audit(ctx: HRRequestContext, action: str, target: str) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=None)


async def lists(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "directory.read")
    async with db.session() as s:
        depts = (await s.execute(text("select id, code, name from hr.departments order by name"))).all()
        desig = (await s.execute(text("select g.id, g.title, d.code, g.level, g.gross_min, g.gross_max from hr.designations g "
                                      "left join hr.departments d on d.id=g.department_id order by d.code nulls first, g.level, g.title"))).all()
        shifts = (await s.execute(text("select id, name, start_time, end_time from hr.shifts order by start_time"))).all()
        hols = (await s.execute(text("select holiday_date, name from hr.holidays where holiday_date >= :y order by holiday_date"),
                                {"y": date(clock.today().year, 1, 1)})).all()
        skills = (await s.execute(text("select name, category from hr.skills order by category, name"))).all()
    pay = rbac.can(ctx, "masterdata.manage")  # pay bands are for the people who maintain them
    return {"departments": [{"id": r[0], "code": r[1], "name": r[2]} for r in depts],
            "designations": [{"id": r[0], "title": r[1], "department_code": r[2], "level": r[3], **({"gross_min": r[4], "gross_max": r[5]} if pay else {})} for r in desig],
            "shifts": [{"id": r[0], "name": r[1], "start_time": r[2].strftime("%H:%M"), "end_time": r[3].strftime("%H:%M")} for r in shifts],
            "holidays": [{"date": r[0].isoformat(), "name": r[1]} for r in hols],
            "skills": [{"name": r[0], "category": r[1]} for r in skills]}


async def save_department(ctx: HRRequestContext, code: str, name: str, dept_id: int | None = None) -> dict:
    rbac.authorize(ctx, "masterdata.manage")
    code, name = code.strip().upper(), name.strip()
    async with db.session() as s, s.begin():
        clash = (await s.execute(text("select id from hr.departments where code=:c and id <> coalesce(:i, -1)"), {"c": code, "i": dept_id})).first()
        if clash:
            raise Conflict(f"Department code {code} is already used.")
        if dept_id is None:
            dept_id = (await s.execute(text("insert into hr.departments (code, name) values (:c,:n) returning id"), {"c": code, "n": name})).scalar_one()
        elif not (await s.execute(text("update hr.departments set code=:c, name=:n where id=:i"), {"c": code, "n": name, "i": dept_id})).rowcount:
            raise NotFound("No such department.")
        s.add(_audit(ctx, "masterdata.department", f"department:{dept_id}"))
    return {"id": dept_id, "code": code, "name": name}


async def save_designation(ctx: HRRequestContext, data: dict, desig_id: int | None = None) -> dict:
    rbac.authorize(ctx, "masterdata.manage")
    if data["gross_min"] > data["gross_max"]:
        raise Invalid("The minimum pay must not exceed the maximum.")
    async with db.session() as s, s.begin():
        dept = None
        if data.get("department_code"):
            dept = (await s.execute(text("select id from hr.departments where code=:c"), {"c": data["department_code"]})).scalar()
            if dept is None:
                raise Invalid(f"Unknown department {data['department_code']}.")
        p = {"t": data["title"].strip(), "d": dept, "l": data["level"], "a": data["gross_min"], "b": data["gross_max"]}
        if desig_id is None:
            desig_id = (await s.execute(text("insert into hr.designations (title, department_id, level, gross_min, gross_max) values (:t,:d,:l,:a,:b) returning id"), p)).scalar_one()
        elif not (await s.execute(text("update hr.designations set title=:t, department_id=:d, level=:l, gross_min=:a, gross_max=:b where id=:i"), {**p, "i": desig_id})).rowcount:
            raise NotFound("No such designation.")
        s.add(_audit(ctx, "masterdata.designation", f"designation:{desig_id}"))
    return {"id": desig_id}


async def save_shift(ctx: HRRequestContext, name: str, start: time, end: time, shift_id: int | None = None) -> dict:
    rbac.authorize(ctx, "masterdata.manage")
    if start == end:
        raise Invalid("A shift must start and end at different times.")
    async with db.session() as s, s.begin():
        p = {"n": name.strip(), "a": start, "b": end}
        if shift_id is None:
            shift_id = (await s.execute(text("insert into hr.shifts (name, start_time, end_time) values (:n,:a,:b) returning id"), p)).scalar_one()
        elif not (await s.execute(text("update hr.shifts set name=:n, start_time=:a, end_time=:b where id=:i"), {**p, "i": shift_id})).rowcount:
            raise NotFound("No such shift.")
        s.add(_audit(ctx, "masterdata.shift", f"shift:{shift_id}"))
    return {"id": shift_id}


async def add_holiday(ctx: HRRequestContext, day: date, name: str) -> dict:
    rbac.authorize(ctx, "masterdata.manage")
    if day <= clock.today():
        raise Invalid("Add holidays ahead of time: past days were already counted for attendance and leave.")
    async with db.session() as s, s.begin():
        if (await s.execute(text("select 1 from hr.holidays where holiday_date=:d"), {"d": day})).first():
            raise Conflict("That day is already a holiday.")
        await s.execute(text("insert into hr.holidays (holiday_date, name) values (:d,:n)"), {"d": day, "n": name.strip()})
        s.add(_audit(ctx, "masterdata.holiday_add", f"holiday:{day.isoformat()}"))
    return {"date": day.isoformat(), "name": name.strip()}


async def remove_holiday(ctx: HRRequestContext, day: date) -> dict:
    rbac.authorize(ctx, "masterdata.manage")
    if day <= clock.today():
        raise Invalid("Only a future holiday can be removed.")
    async with db.session() as s, s.begin():
        if not (await s.execute(text("delete from hr.holidays where holiday_date=:d"), {"d": day})).rowcount:
            raise NotFound("That day is not a holiday.")
        s.add(_audit(ctx, "masterdata.holiday_remove", f"holiday:{day.isoformat()}"))
    return {"removed": day.isoformat()}


async def add_skill(ctx: HRRequestContext, name: str, category: str) -> dict:
    """A skill vacancies may require. Skills are never removed: CVs were screened and people were tagged with them."""
    rbac.authorize(ctx, "masterdata.manage")
    name, category = name.strip(), category.strip().lower()
    async with db.session() as s, s.begin():
        if (await s.execute(text("select 1 from hr.skills where lower(name)=lower(:n)"), {"n": name})).first():
            raise Conflict(f"{name} is already on the skills list.")
        await s.execute(text("insert into hr.skills (name, category) values (:n,:c)"), {"n": name, "c": category})
        s.add(_audit(ctx, "masterdata.skill_add", f"skill:{name}"))
    return {"name": name, "category": category}


async def add_working_days(s: AsyncSession, start: date, n: int) -> date:
    """The date `n` working days after `start` (weekly off days and holidays skipped). Used for acknowledgement and help desk deadlines."""
    hol = {r[0] for r in await s.execute(text("select holiday_date from hr.holidays where holiday_date between :a and :b"), {"a": start, "b": start + timedelta(days=7 * n + 14)})}
    d = start
    while n > 0:
        d += timedelta(days=1)
        if clock.is_work_day(d, hol):
            n -= 1
    return d
