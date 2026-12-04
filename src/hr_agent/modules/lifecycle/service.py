"""Employee lifecycle: onboarding, offboarding and transfer workflows made of cross-department tasks, tracked until every task is done.

Who does what:
- Onboarding starts after an HR executive confirms in chat (it only creates tasks). Offboarding and transfers are *proposals*: the HR manager approves
  through the approval engine, and the approved payload is what runs. The assistant has no tool that completes a task or changes an employee record.
- Tasks are completed by people in the owning department (IT, Finance, HR, Admin). The last completed task completes the workflow, and only then does the
  completion step change the employee (onboarding: becomes probation and gets a login; offboarding: becomes resigned, or terminated after a termination; transfer: department and manager change).
- Everything the assistant sees is an employee code and task titles; names appear only in the approver view.
"""
import json
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.assets import service as assets
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.employees import history
from hr_agent.modules.lifecycle.templates import NOTICE_DAYS, OWNER_DEPARTMENTS, PROBATION_DAYS, TEMPLATES
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import locks

MAX_BACKDATE_DAYS = 60
MAX_TRANSFER_LEAD_DAYS = 90


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


async def _employee(s: AsyncSession, code: str, *, lock: bool = False):
    r = (await s.execute(text("select e.id, e.code, e.full_name, e.status, e.employment_type, e.join_date, e.exit_date, e.manager_id, e.department_id, e.email, d.code dept "
                              "from hr.employees e left join hr.departments d on d.id=e.department_id where e.code=:c" + (" for update of e" if lock else "")),
                         {"c": (code or "").strip().upper()})).mappings().first()
    if not r:
        raise NotFound("Employee not found")
    return r


def _scope(ctx: HRRequestContext) -> tuple[str, dict]:
    """HR roles see every workflow; a manager sees only their direct reports'."""
    if "lifecycle.read_all" in rbac.PERMISSIONS.get(ctx.role, set()):
        return "true", {}
    rbac.authorize(ctx, "lifecycle.read_reports")
    return "e.manager_id = :me", {"me": ctx.employee_id}


# ---- reading ---------------------------------------------------------------------------------------------------------------
async def list_workflows(ctx: HRRequestContext, *, status: str | None = None, kind: str | None = None) -> list[dict]:
    cond, p = _scope(ctx)
    where, params = [cond], {**p, "today": clock.today()}
    if status:
        where.append("w.status=:st"); params["st"] = status
    if kind:
        where.append("w.kind=:k"); params["k"] = kind
    async with db.session() as s:
        rows = (await s.execute(text(
            "select w.id, w.kind, e.code, w.status, w.started_at, w.completed_at, count(t.id) total, count(t.id) filter (where t.status='done') done, "
            "count(t.id) filter (where t.status='open' and t.due_date < :today) overdue from hr.workflows w join hr.employees e on e.id=w.employee_id "
            f"left join hr.hr_tasks t on t.workflow_id=w.id where {' and '.join(where)} group by w.id, e.code order by w.started_at desc, w.id desc limit 50"), params)).all()
    return [{"id": r[0], "kind": r[1], "employee_code": r[2], "status": r[3], "started_at": r[4], "completed_at": r[5], "tasks_total": r[6], "tasks_done": r[7], "overdue_tasks": r[8]} for r in rows]


async def get_workflow(ctx: HRRequestContext, *, workflow_id: int | None = None, employee_code: str | None = None, kind: str | None = None) -> dict:
    cond, p = _scope(ctx)
    where, params = [cond], dict(p)
    if workflow_id is not None:
        where.append("w.id=:w"); params["w"] = workflow_id
    else:
        where.append("e.code=:c"); params["c"] = (employee_code or "").strip().upper()
        if kind:
            where.append("w.kind=:k"); params["k"] = kind
    async with db.session() as s:
        w = (await s.execute(text(f"select w.id, w.kind, e.code, w.status, w.started_at, w.completed_at, w.params from hr.workflows w join hr.employees e on e.id=w.employee_id "
                                  f"where {' and '.join(where)} order by (w.status='open') desc, w.started_at desc limit 1"), params)).first()
        if not w:
            raise NotFound("No workflow found")
        tasks = (await s.execute(text("select id, title, owner_department, due_date, status, completed_at from hr.hr_tasks where workflow_id=:w order by due_date, id"), {"w": w[0]})).all()
    today = clock.today()
    t_out = [{"id": t[0], "title": t[1], "owner_department": t[2], "due_date": t[3], "status": t[4], "overdue": t[4] == "open" and t[3] < today, "completed_at": t[5],
              "workflow_id": w[0], "workflow_kind": w[1], "employee_code": w[2]} for t in tasks]
    return {"id": w[0], "kind": w[1], "employee_code": w[2], "status": w[3], "started_at": w[4], "completed_at": w[5], "params": w[6], "tasks_total": len(t_out),
            "tasks_done": sum(1 for t in t_out if t["status"] == "done"), "overdue_tasks": sum(1 for t in t_out if t["overdue"]), "tasks": t_out}


def _owners_of(dept_code: str | None) -> list[str]:
    return [o for o, codes in OWNER_DEPARTMENTS.items() if dept_code in codes]


async def _my_dept_code(s: AsyncSession, ctx: HRRequestContext) -> str | None:
    if ctx.department_id is None:
        return None
    return (await s.execute(text("select code from hr.departments where id=:i"), {"i": ctx.department_id})).scalar()


async def my_tasks(ctx: HRRequestContext, *, scope: str = "mine") -> list[dict]:
    """Open tasks for the caller's department (IT staff see IT and Admin tasks, and so on). HR roles may ask for `all`."""
    rbac.authorize(ctx, "lifecycle.complete_task")
    today = clock.today()
    async with db.session() as s:
        if scope == "all":
            rbac.authorize(ctx, "lifecycle.read_all")
            where, params = "t.status='open'", {}
        else:
            owners = _owners_of(await _my_dept_code(s, ctx))
            if not owners:
                return []
            where, params = "t.status='open' and t.owner_department = any(:o)", {"o": owners}
        rows = (await s.execute(text(f"select t.id, t.title, t.owner_department, t.due_date, t.status, w.id, w.kind, e.code from hr.hr_tasks t join hr.workflows w on w.id=t.workflow_id "
                                     f"join hr.employees e on e.id=w.employee_id where {where} and w.status='open' order by t.due_date, t.id limit 100"), params)).all()
    return [{"id": r[0], "title": r[1], "owner_department": r[2], "due_date": r[3], "status": r[4], "overdue": r[3] < today, "workflow_id": r[5], "workflow_kind": r[6], "employee_code": r[7]} for r in rows]


# ---- creating a workflow ------------------------------------------------------------------------------------------------------
async def _create(s: AsyncSession, kind: str, emp, started_by: int, params: dict, approval_id: int | None = None) -> int:
    anchor_key, specs = TEMPLATES[kind]
    anchor = date.fromisoformat(params[anchor_key])
    dup = (await s.execute(text("select id from hr.workflows where kind=:k and employee_id=:e and status='open'"), {"k": kind, "e": emp["id"]})).first()
    if dup:
        raise Conflict(f"{emp['code']} already has an open {kind} workflow.")
    wid = (await s.execute(text("insert into hr.workflows (kind, employee_id, status, started_by_id, started_at, params, approval_id) values (:k,:e,'open',:b,:n,cast(:p as json),:a) returning id"),
                           {"k": kind, "e": emp["id"], "b": started_by, "n": clock.now(), "p": json.dumps(params), "a": approval_id})).scalar_one()
    await s.execute(text("insert into hr.hr_tasks (workflow, workflow_id, title, owner_department, related_employee_id, due_date, status) values (:w,:wid,:t,:o,:e,:d,'open')"),
                    [{"w": f"{kind}:{emp['code']}", "wid": wid, "t": sp.title, "o": sp.owner, "e": emp["id"], "d": anchor + timedelta(days=sp.offset_days)} for sp in specs])
    return wid


async def start_onboarding(ctx: HRRequestContext, employee_code: str) -> dict:
    rbac.authorize(ctx, "lifecycle.start_onboarding")
    async with db.session() as s, s.begin():
        emp = await _employee(s, employee_code, lock=True)
        if emp["status"] != "onboarding":
            raise Invalid(f"{emp['code']} is '{emp['status']}', not 'onboarding'. Onboarding starts for an employee record created by HR with status onboarding.")
        wid = await _create(s, "onboarding", emp, ctx.employee_id, {"join_date": emp["join_date"].isoformat()})
        await notifications.notify(s, emp["manager_id"], "workflow", "New team member joining",
                                   f"{emp['code']} joins on {emp['join_date'].isoformat()}. HR has started their onboarding checklist.", f"workflow:{wid}")
        s.add(_audit(ctx, "lifecycle.start_onboarding", emp["code"], {"workflow_id": wid}))
    return {"workflow_id": wid, "kind": "onboarding", "employee_code": emp["code"], "tasks": len(TEMPLATES["onboarding"][1]), "join_date": emp["join_date"].isoformat()}


# ---- offboarding and transfer are proposals ---------------------------------------------------------------------------------------
def _notice(emp) -> int | None:
    if emp["employment_type"] == "contract":
        return None
    return NOTICE_DAYS["probation"] if emp["status"] == "probation" else NOTICE_DAYS["permanent"]


async def preview_offboarding(ctx: HRRequestContext, employee_code: str, resignation_date: date) -> dict:
    """Tentative notice and last working day, plus unused annual leave in days. Never any salary or settlement figure."""
    rbac.authorize(ctx, "lifecycle.read_all")
    async with db.session() as s:
        emp = await _employee(s, employee_code)
        if emp["status"] not in ("active", "probation"):
            raise Invalid(f"{emp['code']} is '{emp['status']}', not an active employee.")
        bal = (await s.execute(text("select entitled-used-pending from hr.leave_balances where employee_id=:e and leave_type='annual' and year=:y"), {"e": emp["id"], "y": clock.today().year})).scalar()
        open_wf = (await s.execute(text("select 1 from hr.workflows where kind='offboarding' and employee_id=:e and status='open'"), {"e": emp["id"]})).first() is not None
        held = await assets.count_held(s, emp["id"])
    n = _notice(emp)
    return {"employee_code": emp["code"], "notice_days": n, "tentative_last_working_day": None if n is None else resignation_date + timedelta(days=n),
            "annual_leave_days_available": bal, "has_open_offboarding": open_wf, "assets_to_return": held,
            "note": ("Contract staff follow their contract: give the last working day explicitly." if n is None else
                     f"Notice is {n} days ({'probation' if emp['status'] == 'probation' else 'confirmed permanent employee'}). The settlement estimate is prepared by Finance.")}


async def propose_offboarding(ctx: HRRequestContext, employee_code: str, resignation_date: date, last_working_day: date | None = None) -> dict:
    rbac.authorize(ctx, "lifecycle.propose")
    today = clock.today()
    if resignation_date > today:
        raise Invalid("The resignation date cannot be in the future.")
    if (today - resignation_date).days > MAX_BACKDATE_DAYS:
        raise Invalid(f"The resignation date is more than {MAX_BACKDATE_DAYS} days ago; contact the HR manager.")
    async with db.session() as s, s.begin():
        emp = await _employee(s, employee_code)
        if emp["id"] == ctx.employee_id:
            raise NotAllowed("You cannot start your own offboarding; ask another HR colleague.")
        if emp["status"] not in ("active", "probation"):
            raise Invalid(f"{emp['code']} is '{emp['status']}', not an active employee.")
        notice = _notice(emp)
        if last_working_day is None:
            if notice is None:
                raise Invalid("Contract staff follow their contract: give the last working day.")
            last_working_day = resignation_date + timedelta(days=notice)
        if last_working_day < resignation_date:
            raise Invalid("The last working day is before the resignation date.")
        shortfall = max((resignation_date + timedelta(days=notice) - last_working_day).days, 0) if notice is not None else 0
        _dup = (await s.execute(text("select 1 from hr.workflows where kind='offboarding' and employee_id=:e and status='open'"), {"e": emp["id"]})).first()
        pend = (await s.execute(text("select id from approval.requests where type='offboarding_start' and status='pending' and payload->>'employee_code'=:c"), {"c": emp["code"]})).first()
        if _dup or pend:
            raise Conflict(f"{emp['code']} already has an offboarding in progress or waiting for approval.")
        payload = {"employee_code": emp["code"], "resignation_date": resignation_date.isoformat(), "last_working_day": last_working_day.isoformat(),
                   "notice_days": notice, "notice_shortfall_days": shortfall}
        req = await approvals.create(s, type_="offboarding_start", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        s.add(_audit(ctx, "lifecycle.propose_offboarding", emp["code"], {"approval_id": req.id}))
    return {"submitted": True, "approval_id": req.id, "status": "pending", "approver": "HR manager", "employee_code": emp["code"], "last_working_day": last_working_day.isoformat(),
            "notice_shortfall_days": shortfall}


async def propose_transfer(ctx: HRRequestContext, employee_code: str, to_department_code: str, effective_date: date, to_manager_code: str | None = None) -> dict:
    rbac.authorize(ctx, "lifecycle.propose")
    today = clock.today()
    if not today <= effective_date <= today + timedelta(days=MAX_TRANSFER_LEAD_DAYS):
        raise Invalid(f"The effective date must be between today and {MAX_TRANSFER_LEAD_DAYS} days ahead.")
    async with db.session() as s, s.begin():
        emp = await _employee(s, employee_code)
        if emp["status"] not in ("active", "probation"):
            raise Invalid(f"{emp['code']} is '{emp['status']}', not an active employee.")
        dept = (await s.execute(text("select code, name from hr.departments where code=:c"), {"c": (to_department_code or "").strip().upper()})).first()
        if not dept:
            raise Invalid("Unknown department code. Use a code such as ENG, PRD, SAL, SUP, HR, FIN, ITA or OPS.")
        mgr = None
        if to_manager_code:
            mgr = await _employee(s, to_manager_code)
            if mgr["id"] == emp["id"] or mgr["status"] not in ("active", "probation"):
                raise Invalid("The new manager must be a different, active employee.")
        if dept[0] == emp["dept"] and (mgr is None or mgr["id"] == emp["manager_id"]):
            raise Invalid("That is not a change: the employee is already in that department with that manager.")
        cur_mgr = (await s.execute(text("select code from hr.employees where id=:i"), {"i": emp["manager_id"]})).scalar() if emp["manager_id"] else None
        _dup = (await s.execute(text("select 1 from hr.workflows where kind='transfer' and employee_id=:e and status='open'"), {"e": emp["id"]})).first()
        pend = (await s.execute(text("select id from approval.requests where type='transfer' and status='pending' and payload->>'employee_code'=:c"), {"c": emp["code"]})).first()
        if _dup or pend:
            raise Conflict(f"{emp['code']} already has a transfer in progress or waiting for approval.")
        payload = {"employee_code": emp["code"], "from_department": emp["dept"], "to_department": dept[0], "from_manager": cur_mgr, "to_manager": mgr["code"] if mgr else None,
                   "effective_date": effective_date.isoformat()}
        req = await approvals.create(s, type_="transfer", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        s.add(_audit(ctx, "lifecycle.propose_transfer", emp["code"], {"approval_id": req.id}))
    return {"submitted": True, "approval_id": req.id, "status": "pending", "approver": "HR manager", "employee_code": emp["code"], "to_department": dept[0], "effective_date": effective_date.isoformat()}


# ---- completing tasks ---------------------------------------------------------------------------------------------------------------
async def complete_task(ctx: HRRequestContext, task_id: int, note: str | None = None) -> dict:
    """A person in the owning department (or the HR manager) marks a task done. The last open task completes the workflow."""
    rbac.authorize(ctx, "lifecycle.complete_task")
    async with db.session() as s, s.begin():
        row = (await s.execute(text("select t.id, t.owner_department, t.status, t.title, w.id, w.kind, w.status, w.employee_id, w.params, e.code from hr.hr_tasks t "
                                    "join hr.workflows w on w.id=t.workflow_id join hr.employees e on e.id=w.employee_id where t.id=:i for update of w, t"), {"i": task_id})).first()
        if not row:
            raise NotFound("Task not found")
        _, owner, tstatus, title, wid, kind, wstatus, emp_id, params, code = row
        if "lifecycle.complete_any" not in rbac.PERMISSIONS.get(ctx.role, set()) and (await _my_dept_code(s, ctx)) not in OWNER_DEPARTMENTS.get(owner, set()):
            raise NotFound("Task not found")  # not your department's task: do not reveal it
        if wstatus != "open":
            raise Conflict(f"The {kind} workflow is already {wstatus}.")
        if tstatus != "open":
            raise Conflict("That task is already done.")
        await s.execute(text("update hr.hr_tasks set status='done', completed_at=:n, completed_by_id=:b where id=:i"), {"n": clock.now(), "b": ctx.employee_id, "i": task_id})
        left = (await s.execute(text("select count(*) from hr.hr_tasks where workflow_id=:w and status='open'"), {"w": wid})).scalar_one()
        total = (await s.execute(text("select count(*) from hr.hr_tasks where workflow_id=:w"), {"w": wid})).scalar_one()
        s.add(_audit(ctx, "lifecycle.complete_task", f"{kind}:{code}", {"task_id": task_id, "task": title, "note": (note or "")[:200] or None}))
        completed = left == 0
        if completed:
            await _complete_workflow(s, ctx, wid, kind, emp_id, params)
    return {"task_id": task_id, "workflow_id": wid, "workflow_status": "completed" if completed else "open", "workflow_completed": completed, "tasks_done": total - left, "tasks_total": total}


async def _complete_workflow(s: AsyncSession, ctx: HRRequestContext, wid: int, kind: str, emp_id: int, params: dict) -> None:
    """Completion step: the only place a workflow changes the employee record."""
    await s.execute(text("update hr.workflows set status='completed', completed_at=:n where id=:w"), {"n": clock.now(), "w": wid})
    emp = (await s.execute(text("select id, code, status, employment_type, join_date, manager_id, department_id, email from hr.employees where id=:i for update"), {"i": emp_id})).mappings().one()
    if kind == "onboarding":
        if emp["status"] == "onboarding":
            probation_end = emp["join_date"] + timedelta(days=PROBATION_DAYS) if emp["employment_type"] == "permanent" else None
            await s.execute(text("update hr.employees set status=:st, probation_end=:pe where id=:i"), {"st": "probation" if probation_end else "active", "pe": probation_end, "i": emp_id})
        if not (await s.execute(text("select 1 from hr.users where employee_id=:i"), {"i": emp_id})).first():
            await s.execute(text("insert into hr.users (employee_id, email, role) values (:i,:e,'employee')"), {"i": emp_id, "e": emp["email"]})  # least privilege; they can now sign in
        if not (await s.execute(text("select 1 from hr.employment_history where employee_id=:i and event_type='join'"), {"i": emp_id})).first():
            await s.execute(text("insert into hr.employment_history (employee_id, event_type, effective_date, note) values (:i,'join',:d,'Onboarding completed')"), {"i": emp_id, "d": emp["join_date"]})
        msg = f"Onboarding for {emp['code']} is complete. They can now sign in."
    elif kind == "offboarding":
        held = await assets.count_held(s, emp_id)
        if held:  # raised inside the task's transaction, so the last task stays open too
            raise Conflict(f"{emp['code']} still holds {held} company asset(s). Take them back on the Assets page before completing the exit.")
        final = "terminated" if params.get("separation_type") in ("termination", "dismissal") else "resigned"
        await s.execute(text("update hr.employees set status=:st, exit_date=coalesce(exit_date, :d) where id=:i"), {"st": final, "d": date.fromisoformat(params["last_working_day"]), "i": emp_id})
        msg = f"Offboarding for {emp['code']} is complete. Their access to this system has ended."
    else:  # transfer
        to_dept = (await s.execute(text("select id from hr.departments where code=:c"), {"c": params["to_department"]})).scalar()
        to_mgr = (await s.execute(text("select id from hr.employees where code=:c"), {"c": params["to_manager"]})).scalar() if params.get("to_manager") else emp["manager_id"]
        await s.execute(text("insert into hr.employment_history (employee_id, event_type, effective_date, from_department_id, to_department_id, note) values (:i,'transfer',:d,:f,:t,'Transfer completed')"),
                        {"i": emp_id, "d": date.fromisoformat(params["effective_date"]), "f": emp["department_id"], "t": to_dept})
        eff = date.fromisoformat(params["effective_date"])
        moved = await locks.is_closed(s, eff)
        if moved:  # finished after that month closed: the job record changes from today instead (pay is not affected by department or manager)
            eff = clock.today()
        await history.record(s, emp_id, eff, "transfer", {"department_id": to_dept, "manager_id": to_mgr})
        msg = f"The transfer of {emp['code']} is complete" + (f", recorded from {eff.isoformat()} because the planned month is closed." if moved else ".")
    starter = (await s.execute(text("select started_by_id from hr.workflows where id=:w"), {"w": wid})).scalar()
    await notifications.notify_many(s, [starter, emp["manager_id"]], "workflow", f"{kind.capitalize()} completed", msg, f"workflow:{wid}")
    s.add(_audit(ctx, f"lifecycle.{kind}_completed", emp["code"], {"workflow_id": wid}))


# ---- approval-engine handlers ---------------------------------------------------------------------------------------------------------
async def _on_offboarding_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    emp = await _employee(s, p["employee_code"], lock=True)
    if emp["status"] not in ("active", "probation"):
        raise Conflict(f"{emp['code']} is now '{emp['status']}'; propose again if still needed.")
    lwd = date.fromisoformat(p["last_working_day"])
    wid = await _create(s, "offboarding", emp, req.requested_by_id, {"resignation_date": p["resignation_date"], "last_working_day": p["last_working_day"], "notice_days": p["notice_days"]}, req.id)
    await s.execute(text("update hr.employees set exit_date=:d where id=:i"), {"d": lwd, "i": emp["id"]})
    if not (await s.execute(text("select 1 from hr.employment_history where employee_id=:i and event_type='resignation'"), {"i": emp["id"]})).first():
        await s.execute(text("insert into hr.employment_history (employee_id, event_type, effective_date, note) values (:i,'resignation',:d,'Resignation recorded')"), {"i": emp["id"], "d": lwd})
    await notifications.notify(s, emp["manager_id"], "workflow", "Offboarding started", f"{emp['code']} has resigned; last working day {lwd.isoformat()}. HR has started the exit checklist.", f"workflow:{wid}")
    await notifications.notify(s, req.requested_by_id, "workflow", "Offboarding approved", f"The offboarding of {emp['code']} was approved and its tasks are open.", f"workflow:{wid}")


async def _on_transfer_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    emp = await _employee(s, p["employee_code"], lock=True)
    if emp["status"] not in ("active", "probation") or emp["dept"] != p["from_department"]:
        raise Conflict(f"{emp['code']} changed since this was proposed; propose again.")
    wid = await _create(s, "transfer", emp, req.requested_by_id, {"effective_date": p["effective_date"], "to_department": p["to_department"], "to_manager": p["to_manager"], "from_department": p["from_department"]}, req.id)
    new_mgr = (await s.execute(text("select id from hr.employees where code=:c"), {"c": p["to_manager"]})).scalar() if p["to_manager"] else None
    await notifications.notify_many(s, [emp["id"], emp["manager_id"], new_mgr], "workflow", "Transfer approved", f"The transfer of {emp['code']} to {p['to_department']} was approved, effective {p['effective_date']}.", f"workflow:{wid}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await notifications.notify(s, req.requested_by_id, "workflow", f"Proposal {status}", f"Your {req.type.replace('_', ' ')} proposal ({req.payload.get('employee_code')}) was {status}.", None)


async def _describe(s: AsyncSession, req) -> dict:
    """Human view for the approver (includes names; never sent to an LLM)."""
    p = req.payload
    emp = (await s.execute(text("select e.full_name, e.status, d.name from hr.employees e left join hr.departments d on d.id=e.department_id where e.code=:c"), {"c": p["employee_code"]})).first()
    base = {"employee_code": p["employee_code"], "employee_name": emp[0] if emp else None, "department": emp[2] if emp else None, "employee_status": emp[1] if emp else None}
    if req.type == "offboarding_start":
        leave = (await s.execute(text("select entitled-used-pending from hr.leave_balances b join hr.employees e on e.id=b.employee_id where e.code=:c and b.leave_type='annual' and b.year=:y"),
                                 {"c": p["employee_code"], "y": date.fromisoformat(p["resignation_date"]).year})).scalar()
        return {**base, "resignation_date": p["resignation_date"], "last_working_day": p["last_working_day"], "notice_days": p["notice_days"], "notice_shortfall_days": p["notice_shortfall_days"],
                "annual_leave_days_available": leave, "tasks_created": [t.title for t in TEMPLATES["offboarding"][1]],
                "note": "Approving records the resignation and opens the exit checklist. Settlement is estimated and authorised by Finance; this does not terminate anyone."}
    return {**base, "from_department": p["from_department"], "to_department": p["to_department"], "from_manager": p["from_manager"], "to_manager": p["to_manager"], "effective_date": p["effective_date"],
            "tasks_created": [t.title for t in TEMPLATES["transfer"][1]], "note": "The employee record changes when the last transfer task is completed. Pay and designation are not changed here."}


for _type, _approve in (("offboarding_start", _on_offboarding_approved), ("transfer", _on_transfer_approved)):
    approvals.register(_type, Handler(on_approved=_approve, on_closed=_on_closed, describe=_describe))
approvals.AGENT_HIDDEN |= {"employee_name"}  # names are for the human approver only

