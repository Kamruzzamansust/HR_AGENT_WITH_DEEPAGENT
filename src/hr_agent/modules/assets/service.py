"""Assets: register, hand to a person, take back, retire. Every move is kept in `asset_assignments` and audited.

An asset is in_stock -> assigned -> in_stock ... -> retired. Taking it back records its condition: good, damaged (back in stock; HR
decides on repair or retiring) or lost (status lost, the person no longer holds it). Any charge to the person is a payroll recovery
adjustment that HR asks for separately, never automatic. Only HR (`asset.manage`) moves assets; a person sees what they hold.
"""
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent

CATEGORIES = ("laptop", "phone", "id_card", "access_card", "licence", "other")
CONDITIONS = ("good", "damaged", "lost")
_SELECT = ("select a.id, a.asset_tag, a.category, a.description, a.serial_no, a.status, e.code, e.full_name, x.assigned_on "
           "from hr.assets a left join hr.employees e on e.id=a.assigned_to_id "
           "left join hr.asset_assignments x on x.asset_id=a.id and x.returned_on is null ")


async def count_held(s, employee_id: int) -> int:
    """Assets still with a person, inside the caller's transaction (the exit workflow checks this before it completes)."""
    return (await s.execute(text("select count(*) from hr.assets where assigned_to_id=:e and status='assigned'"), {"e": employee_id})).scalar_one()


def _row(r) -> dict:
    return {"id": r[0], "asset_tag": r[1], "category": r[2], "description": r[3], "serial_no": r[4], "status": r[5],
            "holder_code": r[6], "holder_name": r[7], "assigned_on": r[8].isoformat() if r[8] else None}


def _audit(ctx: HRRequestContext, action: str, asset_id: int, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=f"asset:{asset_id}", status="ok", meta=meta)


async def list_assets(ctx: HRRequestContext, *, status: str | None = None, employee_code: str | None = None) -> list[dict]:
    rbac.authorize(ctx, "asset.manage")
    where, p = ["true"], {}
    if status:
        where.append("a.status=:st")
        p["st"] = status
    if employee_code:
        where.append("e.code=:c")
        p["c"] = employee_code
    async with db.session() as s:
        rows = (await s.execute(text(_SELECT + f"where {' and '.join(where)} order by a.asset_tag limit 500"), p)).all()
    return [_row(r) for r in rows]


async def mine(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "asset.read_self")
    async with db.session() as s:
        rows = (await s.execute(text(_SELECT + "where a.assigned_to_id=:me order by a.asset_tag"), {"me": ctx.employee_id})).all()
    return [_row(r) for r in rows]


async def register(ctx: HRRequestContext, tag: str, category: str, description: str, serial_no: str | None) -> dict:
    rbac.authorize(ctx, "asset.manage")
    if category not in CATEGORIES:
        raise Invalid(f"Category must be one of {', '.join(CATEGORIES)}.")
    tag = tag.strip().upper()
    async with db.session() as s, s.begin():
        if (await s.execute(text("select 1 from hr.assets where asset_tag=:t"), {"t": tag})).first():
            raise Conflict(f"Asset tag {tag} is already registered.")
        aid = (await s.execute(text("insert into hr.assets (asset_tag, category, description, serial_no, status) values (:t,:c,:d,:s,'in_stock') returning id"),
                               {"t": tag, "c": category, "d": description.strip(), "s": (serial_no or "").strip() or None})).scalar_one()
        s.add(_audit(ctx, "asset.register", aid))
    return {"id": aid, "asset_tag": tag, "status": "in_stock"}


async def _locked(s, asset_id: int):
    r = (await s.execute(text("select id, status, assigned_to_id from hr.assets where id=:i for update"), {"i": asset_id})).first()
    if r is None:
        raise NotFound("No such asset.")
    return r


async def assign(ctx: HRRequestContext, asset_id: int, employee_code: str, note: str | None) -> dict:
    rbac.authorize(ctx, "asset.manage")
    async with db.session() as s, s.begin():
        a = await _locked(s, asset_id)
        if a[1] != "in_stock":
            raise Conflict(f"The asset is {a[1].replace('_', ' ')}; only an asset in stock can be handed out.")
        eid = (await s.execute(text("select id from hr.employees where code=:c and status in ('active','probation','onboarding')"), {"c": employee_code})).scalar()
        if eid is None:
            raise Invalid(f"{employee_code} is not a current employee.")
        await s.execute(text("update hr.assets set status='assigned', assigned_to_id=:e where id=:i"), {"e": eid, "i": asset_id})
        await s.execute(text("insert into hr.asset_assignments (asset_id, employee_id, assigned_on, note) values (:a,:e,:d,:n)"),
                        {"a": asset_id, "e": eid, "d": clock.today(), "n": (note or "").strip()[:200] or None})
        s.add(_audit(ctx, "asset.assign", asset_id, {"employee": employee_code}))
    return {"id": asset_id, "status": "assigned", "holder_code": employee_code}


async def take_back(ctx: HRRequestContext, asset_id: int, note: str | None, condition: str = "good") -> dict:
    rbac.authorize(ctx, "asset.manage")
    if condition not in CONDITIONS:
        raise Invalid(f"Condition is one of: {', '.join(CONDITIONS)}.")
    if condition != "good" and not (note or "").strip():
        raise Invalid("Say what happened to the asset.")
    async with db.session() as s, s.begin():
        a = await _locked(s, asset_id)
        if a[1] != "assigned":
            raise Conflict("The asset is not with anyone.")
        await s.execute(text("update hr.asset_assignments set returned_on=:d, note=coalesce(:n, note), condition=:c where asset_id=:a and returned_on is null"),
                        {"d": clock.today(), "n": (note or "").strip()[:200] or None, "c": condition, "a": asset_id})
        status = "lost" if condition == "lost" else "in_stock"
        await s.execute(text("update hr.assets set status=:st, assigned_to_id=null where id=:i"), {"st": status, "i": asset_id})
        s.add(_audit(ctx, "asset.return", asset_id, {"condition": condition}))
    return {"id": asset_id, "status": status}


async def retire(ctx: HRRequestContext, asset_id: int) -> dict:
    rbac.authorize(ctx, "asset.manage")
    async with db.session() as s, s.begin():
        a = await _locked(s, asset_id)
        if a[1] != "in_stock":
            raise Conflict("Take the asset back before retiring it.")
        await s.execute(text("update hr.assets set status='retired' where id=:i"), {"i": asset_id})
        s.add(_audit(ctx, "asset.retire", asset_id))
    return {"id": asset_id, "status": "retired"}
