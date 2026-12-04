"""System administration: the audit log viewer and login (user and role) administration. People's screens only; the assistant has no tool here.

Logins: the system administrator (`user.manage`) creates a login for an employee, switches a login off or on, and changes roles. Lowering a
role takes effect at once (less access is always safe). Raising someone to a privileged role (HR executive, HR manager, payroll officer,
system administrator) is a `role_grant` request the HR manager approves; the approver is never the person whose role changes. Nobody
changes their own login.

Audit log: the HR manager and the system administrator (`audit.read`) search it. It shows who did what to which record and when, never the
content (the services keep content out of the log). Reading the log is itself logged.
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.core.pagination import PageParams
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications

PRIVILEGED = ("hr_executive", "hr_manager", "payroll_officer", "sysadmin")  # raising anyone to one of these needs the HR manager's approval


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


# ---- audit log ----------------------------------------------------------------------------------------------------------------
async def audit_log(ctx: HRRequestContext, page: PageParams, *, action: str | None = None, actor_code: str | None = None, target: str | None = None,
                    since: date | None = None, until: date | None = None, status: str | None = None) -> dict:
    rbac.authorize(ctx, "audit.read")
    where, p = ["true"], {}
    if action:
        where.append("a.action like :act"); p["act"] = action.strip().lower() + "%"
    if actor_code:
        where.append("e.code = :ac"); p["ac"] = actor_code.strip().upper()
    if target:
        where.append("a.target ilike :tg"); p["tg"] = f"%{target.strip()}%"
    if since:
        where.append("a.ts >= :since"); p["since"] = datetime.combine(since, time.min, tzinfo=clock.TZ)
    if until:
        where.append("a.ts < :until"); p["until"] = datetime.combine(until + timedelta(days=1), time.min, tzinfo=clock.TZ)
    if status:
        where.append("a.status = :st"); p["st"] = status
    cond = " and ".join(where)
    base = f"from audit.events a left join hr.users u on u.id=a.actor_id left join hr.employees e on e.id=u.employee_id where {cond}"
    async with db.session() as s, s.begin():
        total = (await s.execute(text(f"select count(*) {base}"), p)).scalar_one()
        rows = (await s.execute(text(f"select a.id, a.ts, a.role, a.action, a.target, a.status, a.meta, e.code, e.full_name {base} order by a.id desc limit :n offset :o"),
                                {**p, "n": page.page_size, "o": page.offset})).all()
        s.add(_audit(ctx, "audit.read", "audit log", {k: str(v) for k, v in (("action", action), ("actor", actor_code), ("target", target), ("since", since), ("until", until), ("status", status)) if v}))
    return {"items": [{"id": r[0], "ts": r[1], "role": r[2], "action": r[3], "target": r[4], "status": r[5], "meta": r[6], "actor_code": r[7], "actor_name": r[8]} for r in rows],
            "total": total, "page": page.page, "page_size": page.page_size}


# ---- logins --------------------------------------------------------------------------------------------------------------------
async def list_users(ctx: HRRequestContext, page: PageParams, q: str | None = None) -> dict:
    rbac.authorize(ctx, "user.manage")
    cond, p = "true", {}
    if q and q.strip():
        cond, p = "(e.code ilike :q or e.full_name ilike :q or u.email ilike :q)", {"q": f"%{q.strip()}%"}
    base = f"from hr.users u join hr.employees e on e.id=u.employee_id where {cond}"
    async with db.session() as s:
        total = (await s.execute(text(f"select count(*) {base}"), p)).scalar_one()
        rows = (await s.execute(text(f"select u.id, u.email, u.role, u.is_active, e.code, e.full_name, e.status, "
                                     "exists(select 1 from approval.requests r where r.type='role_grant' and r.status='pending' and (r.payload->>'user_id')::int=u.id) "
                                     f"{base} order by e.full_name limit :n offset :o"), {**p, "n": page.page_size, "o": page.offset})).all()
    return {"items": [{"user_id": r[0], "email": r[1], "role": r[2], "is_active": r[3], "employee_code": r[4], "full_name": r[5], "employee_status": r[6],
                       "role_change_pending": r[7]} for r in rows], "total": total, "page": page.page, "page_size": page.page_size}


KEEP_ONE = ("hr_manager", "sysadmin")  # without one of each, approvals or login administration stop for everyone


async def _guard_last(s: AsyncSession, user_id: int, role: str) -> None:
    """Refuse to switch off or move away the last active login holding a role the system cannot run without."""
    if role not in KEEP_ONE:
        return
    others = (await s.execute(text("select count(*) from hr.users u join hr.employees e on e.id=u.employee_id where u.role=:r and u.is_active "
                                   "and e.status in ('active','probation') and u.id <> :i"), {"r": role, "i": user_id})).scalar_one()
    if not others:
        raise Conflict(f"This is the only active {role.replace('_', ' ')} login. Give someone else that role first.")


async def _propose_role(s: AsyncSession, ctx: HRRequestContext, user, to_role: str, reason: str) -> int:
    reason = reason.strip()
    if len(reason) < 3:
        raise Invalid("Give the reason for this role; the HR manager reads it.")
    if (await s.execute(text("select 1 from approval.requests where type='role_grant' and status='pending' and (payload->>'user_id')::int=:u"), {"u": user["id"]})).first():
        raise Conflict("A role change for this login is already waiting for the HR manager.")
    payload = {"user_id": user["id"], "employee_code": user["code"], "from_role": user["role"], "to_role": to_role, "reason": reason[:120]}
    req = await approvals.create(s, type_="role_grant", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
    s.add(_audit(ctx, "user.role_propose", f"user:{user['id']}", {"to": to_role, "approval_id": req.id}))
    return req.id


def _check_role(role: str) -> None:
    if role not in rbac.ROLES:
        raise Invalid(f"Role must be one of {', '.join(rbac.ROLES)}.")


async def create_user(ctx: HRRequestContext, employee_code: str, email: str, role: str, reason: str) -> dict:
    """A login for a current employee who has none. A privileged role starts as 'employee' and goes to the HR manager for approval."""
    rbac.authorize(ctx, "user.manage")
    _check_role(role)
    email = email.strip().lower()
    async with db.session() as s, s.begin():
        e = (await s.execute(text("select id, code from hr.employees where code=:c and status in ('active','probation','onboarding')"), {"c": employee_code.strip().upper()})).first()
        if not e:
            raise NotFound("No current employee with that code.")
        if (await s.execute(text("select 1 from hr.users where employee_id=:e"), {"e": e[0]})).first():
            raise Conflict(f"{e[1]} already has a login.")
        if (await s.execute(text("select 1 from hr.users where lower(email)=:m"), {"m": email})).first():
            raise Conflict("That email is already used by another login.")
        start = "employee" if role in PRIVILEGED else role
        uid = (await s.execute(text("insert into hr.users (employee_id, email, role, is_active) values (:e,:m,:r,true) returning id"), {"e": e[0], "m": email, "r": start})).scalar_one()
        s.add(_audit(ctx, "user.create", f"user:{uid}", {"employee": e[1], "role": start}))
        approval = await _propose_role(s, ctx, {"id": uid, "code": e[1], "role": start}, role, reason) if role in PRIVILEGED else None
    return {"user_id": uid, "role": start, "approval_id": approval, "status": "waiting for the HR manager" if approval else "done"}


async def update_user(ctx: HRRequestContext, user_id: int, *, role: str | None = None, active: bool | None = None, reason: str = "") -> dict:
    """Switch a login off or on, or change its role. Lowering a role is immediate; raising to a privileged role goes to the HR manager."""
    rbac.authorize(ctx, "user.manage")
    if user_id == int(ctx.user_id):
        raise NotAllowed("Someone else changes your own login.")
    async with db.session() as s, s.begin():
        u = (await s.execute(text("select u.id, u.role, u.is_active, e.code, e.id emp from hr.users u join hr.employees e on e.id=u.employee_id where u.id=:i for update of u"),
                             {"i": user_id})).mappings().first()
        if not u:
            raise NotFound("Login not found")
        out = {"user_id": user_id, "approval_id": None}
        if active is False and u["is_active"]:
            await _guard_last(s, user_id, u["role"])
        if active is not None and active != u["is_active"]:
            await s.execute(text("update hr.users set is_active=:a where id=:i"), {"a": active, "i": user_id})
            s.add(_audit(ctx, "user.enable" if active else "user.disable", f"user:{user_id}", {"reason": reason[:120] or None}))
        if role is not None:
            _check_role(role)
            if role == u["role"]:
                raise Invalid("That is the current role.")
            await _guard_last(s, user_id, u["role"])
            if role in PRIVILEGED:
                out["approval_id"] = await _propose_role(s, ctx, {"id": user_id, "code": u["code"], "role": u["role"]}, role, reason)
            else:
                await s.execute(text("update hr.users set role=:r where id=:i"), {"r": role, "i": user_id})
                await notifications.notify(s, u["emp"], "access", "Your access changed", f"Your role is now {role.replace('_', ' ')}.", None)
                s.add(_audit(ctx, "user.role_change", f"user:{user_id}", {"from": u["role"], "to": role}))
    return {**out, "status": "waiting for the HR manager" if out["approval_id"] else "done"}


# ---- approval handler: role_grant ------------------------------------------------------------------------------------------------
async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    u = (await s.execute(text("select u.role, u.is_active, u.employee_id, e.status from hr.users u join hr.employees e on e.id=u.employee_id "
                              "where u.id=:i for update of u"), {"i": p["user_id"]})).first()
    if not u:
        raise NotFound("The login no longer exists.")
    if u[2] == approver_id:
        raise NotAllowed("You cannot approve a change to your own access.")
    if u[0] != p["from_role"] or not u[1]:
        raise Conflict("The login changed since this was requested; ask again.")
    if u[3] not in ("active", "probation"):
        raise Conflict("This person is no longer a current employee.")
    await s.execute(text("update hr.users set role=:r where id=:i"), {"r": p["to_role"], "i": p["user_id"]})
    await notifications.notify(s, u[2], "access", "Your access changed", f"Your role is now {p['to_role'].replace('_', ' ')}.", None)
    await notifications.notify(s, req.requested_by_id, "access", "Role change approved", f"{p['employee_code']} is now {p['to_role'].replace('_', ' ')}.", None)
    approver_user = (await s.execute(text("select id from hr.users where employee_id=:e"), {"e": approver_id})).scalar()
    s.add(AuditEvent(actor_id=approver_user, role="hr_manager", action="user.role_change", target=f"user:{p['user_id']}", status="ok",
                     meta={"from": p["from_role"], "to": p["to_role"], "approval_id": req.id}))


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await notifications.notify(s, req.requested_by_id, "access", f"Role change {status}", f"The role change for {req.payload['employee_code']} was {status}.", None)


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    e = (await s.execute(text("select e.full_name, g.title, d.name from hr.employees e join hr.designations g on g.id=e.designation_id "
                              "left join hr.departments d on d.id=e.department_id where e.code=:c"), {"c": p["employee_code"]})).first()
    return {"employee_code": p["employee_code"], "employee_name": e[0] if e else None, "designation": e[1] if e else None, "department": e[2] if e else None,
            "from_role": p["from_role"], "to_role": p["to_role"], "reason": p["reason"]}


approvals.register("role_grant", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
