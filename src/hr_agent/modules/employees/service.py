"""Employee master data access: who is signing in, and a user's own profile."""
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db, rbac


async def identity_by_email(email: str) -> dict | None:
    """Active (or probation) employee behind a verified login email, with their role. None if unknown or inactive."""
    async with db.session() as s:
        row = (await s.execute(text(
            "select u.id uid, u.role, e.id eid, e.department_id did, u.email from hr.users u join hr.employees e on e.id=u.employee_id "
            "where lower(u.email)=:e and e.status in ('active','probation')"), {"e": email})).mappings().first()
    return dict(row) if row else None


async def identity_by_user_id(user_id: int) -> dict | None:
    """Same as identity_by_email, for callers that hold a verified user id (the voice worker, from the LiveKit participant identity)."""
    async with db.session() as s:
        row = (await s.execute(text(
            "select u.id uid, u.role, e.id eid, e.department_id did, u.email from hr.users u join hr.employees e on e.id=u.employee_id "
            "where u.id=:i and e.status in ('active','probation')"), {"i": user_id})).mappings().first()
    return dict(row) if row else None


async def my_profile(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "profile.read_self")
    async with db.session() as s:
        row = (await s.execute(text(
            "select e.code, e.full_name, d.name dept, g.title designation, m.full_name manager, e.join_date, e.status "
            "from hr.employees e left join hr.departments d on d.id=e.department_id "
            "join hr.designations g on g.id=e.designation_id left join hr.employees m on m.id=e.manager_id where e.id=:id"),
            {"id": ctx.employee_id})).mappings().first()
    if not row:
        return {"error": "Employee profile not found"}
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(row).items()}


async def list_holidays(ctx: HRRequestContext, *, year: int | None = None, upcoming_only: bool = True) -> list[dict]:
    """Public holidays from the company calendar. Default: those still to come this year."""
    rbac.authorize(ctx, "holiday.read")
    from hr_agent.core import clock
    t = clock.today()
    y = year or t.year
    async with db.session() as s:
        rows = (await s.execute(text("select holiday_date, name from hr.holidays where extract(year from holiday_date)=:y " + ("and holiday_date >= :t " if upcoming_only and y == t.year else "") + "order by holiday_date"),
                                {"y": y, "t": t} if (upcoming_only and y == t.year) else {"y": y})).all()
    return [{"date": r[0].isoformat(), "weekday": r[0].strftime("%A"), "name": r[1]} for r in rows]
