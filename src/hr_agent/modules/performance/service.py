"""Performance and development: appraisal history, skill gaps, mandatory training, PIPs and promotion proposals.

The assistant reads and drafts; people decide. Ratings are never changed here. A PIP change and a promotion are *proposals* the HR manager approves through the approval
engine, and the approved payload (re-checked at approval time) is what runs. Training can be assigned by an HR executive after a confirmation card.
Who sees what: an employee sees their own; a manager sees their reports (direct and indirect); HR roles see everyone. Reads of another person's appraisal data are audited.
The assistant sees employee codes only: names appear in the approver's view, never in tool results.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.discipline import holds
from hr_agent.modules.employees import history
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import policy as pay_policy
from hr_agent.modules.payroll import rules as pay_rules
from hr_agent.modules.performance import rules

_REPORTS_CTE = ("with recursive rep as (select id from hr.employees where manager_id=:me union select e.id from hr.employees e join rep on e.manager_id=rep.id) ")


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


async def _emp(s: AsyncSession, code: str, *, lock: bool = False):
    r = (await s.execute(text("select e.id, e.code, e.full_name, e.status, e.join_date, e.manager_id, e.department_id, e.designation_id, d.code dept, g.title, g.level "
                              "from hr.employees e left join hr.departments d on d.id=e.department_id join hr.designations g on g.id=e.designation_id where e.code=:c" + (" for update of e" if lock else "")),
                         {"c": (code or "").strip().upper()})).mappings().first()
    if not r:
        raise NotFound("Employee not found")
    return r


async def _visible(s: AsyncSession, ctx: HRRequestContext, code: str | None):
    """The employee row this caller may look at: self, a report (manager), or anyone (HR roles). Anyone else gets 'not found'."""
    me = (await s.execute(text("select code from hr.employees where id=:i"), {"i": ctx.employee_id})).scalar()
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    if not code or code.strip().upper() == me:
        rbac.authorize(ctx, "performance.read_self")
        return await _emp(s, me), True
    emp = await _emp(s, code)
    if "performance.read_all" in perms:
        return emp, False
    rbac.authorize(ctx, "performance.read_reports")
    if not (await s.execute(text(_REPORTS_CTE + "select 1 from rep where id=:t"), {"me": ctx.employee_id, "t": emp["id"]})).first():
        raise NotFound("Employee not found")
    return emp, False


def _scope_sql(ctx: HRRequestContext) -> tuple[str, dict]:
    """SQL condition on employees `e` for the list-type reads: HR all, manager their reports, everyone else only themselves."""
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    if "performance.read_all" in perms:
        return "true", {}
    if "performance.read_reports" in perms:
        return "(e.id in (select id from rep) or e.id=:me)", {"me": ctx.employee_id}
    rbac.authorize(ctx, "performance.read_self")
    return "e.id=:me", {"me": ctx.employee_id}


def _with_cte(ctx: HRRequestContext) -> str:
    return _REPORTS_CTE if "performance.read_reports" in rbac.PERMISSIONS.get(ctx.role, set()) and "performance.read_all" not in rbac.PERMISSIONS.get(ctx.role, set()) else ""


# ---- appraisals -----------------------------------------------------------------------------------------------------------------------------
def _cycle_key(c: str) -> str:
    return "0" + c if c == "PROBATION" else c  # PROBATION sorts before the half-year cycles for trend purposes


async def appraisal_history(ctx: HRRequestContext, employee_code: str | None = None) -> dict:
    """Finalized reviews, newest first, with the change in KPI achievement since the previous half-year review."""
    async with db.session() as s, s.begin():
        emp, is_self = await _visible(s, ctx, employee_code)
        rows = (await s.execute(text("select cycle, kpi_achievement_pct, rating, manager_comment, status from hr.performance_reviews where employee_id=:e and status='finalized'"), {"e": emp["id"]})).all()
        if not is_self:
            s.add(_audit(ctx, "performance.read", emp["code"], {"what": "appraisal_history"}))
    reviews = sorted(({"cycle": r[0], "kpi_achievement_pct": r[1], "rating": r[2], "rating_label": rules.RATING_LABELS[r[2]], "manager_comment": r[3]} for r in rows), key=lambda x: _cycle_key(x["cycle"]), reverse=True)
    half = [r for r in reviews if r["cycle"] != "PROBATION"]
    trend = half[0]["kpi_achievement_pct"] - half[1]["kpi_achievement_pct"] if len(half) >= 2 else None
    return {"employee_code": emp["code"], "designation": emp["title"], "reviews": reviews, "kpi_change_since_previous_cycle": trend,
            "note": "Ratings are the manager's finalized decisions. Nothing here changes a rating." if reviews else "No finalized review on record yet."}


async def team_performance(ctx: HRRequestContext, department_code: str | None = None, cycle: str | None = None) -> dict:
    """Manager: their reports' latest review. HR: rating distribution by department (groups under 5 hidden) and the codes with rating 1 or 2."""
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    async with db.session() as s, s.begin():
        if "performance.read_all" in perms:
            cyc = cycle or (await s.execute(text("select max(cycle) from hr.performance_reviews where cycle <> 'PROBATION'"))).scalar()
            rows = (await s.execute(text("select coalesce(d.name,'(no department)'), r.rating, e.code from hr.performance_reviews r join hr.employees e on e.id=r.employee_id left join hr.departments d on d.id=e.department_id "
                                         "where r.cycle=:c and r.status='finalized' and e.status in ('active','probation') and (cast(:d as varchar) is null or d.code=cast(:d as varchar))"), {"c": cyc, "d": department_code.upper() if department_code else None})).all()
            by: dict[str, dict] = {}
            for dept, rating, _ in rows:
                by.setdefault(dept, {}).setdefault(rating, 0)
                by[dept][rating] += 1
            shown = [{"department": d, "reviewed": sum(v.values()), "ratings": {str(k): v.get(k, 0) for k in range(1, 6)}} for d, v in sorted(by.items()) if sum(v.values()) >= rules.MIN_GROUP]
            low = sorted(code for _, rating, code in rows if rating <= 2)
            s.add(_audit(ctx, "performance.read", "team", {"what": "distribution", "cycle": cyc}))
            return {"cycle": cyc, "departments": shown, "departments_hidden_for_small_size": len(by) - len(shown), "rating_1_or_2": low,
                    "note": "Departments with fewer than 5 reviews are not shown."}
        rbac.authorize(ctx, "performance.read_reports")
        rows = (await s.execute(text(_REPORTS_CTE + "select e.code, r.cycle, r.kpi_achievement_pct, r.rating, exists(select 1 from hr.pips p where p.employee_id=e.id and p.status='active') from hr.employees e "
                                     "left join lateral (select cycle, kpi_achievement_pct, rating from hr.performance_reviews where employee_id=e.id and status='finalized' and cycle<>'PROBATION' order by cycle desc limit 1) r on true "
                                     "where e.id in (select id from rep) and e.status in ('active','probation') order by e.code"), {"me": ctx.employee_id})).all()
        s.add(_audit(ctx, "performance.read", "reports", {"what": "team_performance"}))
    return {"members": [{"employee_code": r[0], "cycle": r[1], "kpi_achievement_pct": r[2], "rating": r[3], "rating_label": rules.RATING_LABELS.get(r[3]) if r[3] else None, "on_pip": r[4]} for r in rows]}


async def appraisal_summary(ctx: HRRequestContext, employee_code: str | None = None) -> dict:
    """A factual DRAFT summary for the manager to edit. Suggests no rating, pay or promotion."""
    hist = await appraisal_history(ctx, employee_code)
    gaps = await skill_gaps(ctx, hist["employee_code"])
    train = await incomplete_training(ctx, overdue_only=False, employee_code=hist["employee_code"])
    pip = await pips(ctx, hist["employee_code"])
    latest = next((r for r in hist["reviews"] if r["cycle"] != "PROBATION"), None)
    lines = []
    if latest:
        lines.append(f"In {latest['cycle']} the KPI achievement was {latest['kpi_achievement_pct']}% with a rating of {latest['rating']} ({latest['rating_label'].lower()}).")
        t = hist["kpi_change_since_previous_cycle"]
        if t is not None:
            lines.append(f"That is {'up' if t > 0 else 'down' if t < 0 else 'unchanged'}{'' if t == 0 else f' {abs(t)} points'} compared with the previous cycle.")
    else:
        lines.append("There is no finalized half-year review on record.")
    if pip["active"]:
        lines.append(f"A performance improvement plan is active until {pip['active'][0]['ends_on']}.")
    if gaps["gaps"]:
        lines.append("Skills below the role requirement: " + ", ".join(f"{g['skill']} (needs {g['required']}, has {g['current']})" for g in gaps["gaps"][:3]) + ".")
    elif gaps["required_skills"]:
        lines.append("All skills required for the role are at or above the requirement.")
    if train["overdue"]:
        lines.append(f"{train['overdue']} mandatory training item(s) are overdue.")
    return {"employee_code": hist["employee_code"], "status": "DRAFT for the manager to review and edit", "facts": {"latest": latest, "active_pip": bool(pip["active"]), "skill_gaps": len(gaps["gaps"]), "overdue_mandatory_training": train["overdue"]},
            "draft_text": " ".join(lines), "note": "This summarises recorded facts only. It does not suggest a rating, pay change or promotion; those are the manager's and HR's decisions."}


# ---- skills ---------------------------------------------------------------------------------------------------------------------------------------
async def skill_gaps(ctx: HRRequestContext, employee_code: str | None = None, department_code: str | None = None) -> dict:
    """One person: required level vs current level for the skills their designation needs. Department: which skills most people are below the requirement in (groups under 5 hidden)."""
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    async with db.session() as s, s.begin():
        if department_code:
            if "performance.read_all" not in perms:
                rbac.authorize(ctx, "performance.read_reports")  # a manager's "department" is their own reporting line
            cond, p = ("true", {}) if "performance.read_all" in perms else ("e.id in (select id from rep)", {"me": ctx.employee_id})
            dept = (await s.execute(text("select id, name from hr.departments where code=:c"), {"c": department_code.strip().upper()})).first()
            if not dept:
                raise Invalid("Unknown department code.")
            sql = ((_REPORTS_CTE if "performance.read_all" not in perms else "") + "select e.id, g.id from hr.employees e join hr.designations g on g.id=e.designation_id where e.department_id=:d and e.status in ('active','probation') and " + cond)
            people = (await s.execute(text(sql), {"d": dept[0], **p})).all()
            if len(people) < rules.MIN_GROUP:
                raise Invalid(f"Only {len(people)} people are in scope; groups under {rules.MIN_GROUP} are not analysed together. Ask about individuals instead.")
            ids = [x[0] for x in people]
            rows = (await s.execute(text("select k.name, count(*) filter (where coalesce(es.level,0) < ds.required_level), count(*), round(avg(greatest(ds.required_level - coalesce(es.level,0), 0)),1) "
                                         "from hr.employees e join hr.designation_skills ds on ds.designation_id=e.designation_id join hr.skills k on k.id=ds.skill_id "
                                         "left join hr.employee_skills es on es.employee_id=e.id and es.skill_id=ds.skill_id where e.id = any(:ids) group by k.name order by 2 desc, 1"), {"ids": ids})).all()
            s.add(_audit(ctx, "performance.read", dept[1], {"what": "skill_gaps_group"}))
            return {"department": dept[1], "people": len(ids), "skills": [{"skill": r[0], "below_requirement": r[1], "assessed": r[2], "average_gap": float(r[3])} for r in rows if r[1] > 0]}
        emp, is_self = await _visible(s, ctx, employee_code)
        rows = (await s.execute(text("select k.name, ds.required_level, coalesce(es.level,0) from hr.designation_skills ds join hr.skills k on k.id=ds.skill_id "
                                     "left join hr.employee_skills es on es.employee_id=:e and es.skill_id=ds.skill_id where ds.designation_id=:g order by k.name"), {"e": emp["id"], "g": emp["designation_id"]})).all()
        if not is_self:
            s.add(_audit(ctx, "performance.read", emp["code"], {"what": "skill_gaps"}))
    gaps = sorted(({"skill": r[0], "required": r[1], "current": r[2], "gap": r[1] - r[2]} for r in rows if r[2] < r[1]), key=lambda x: -x["gap"])
    return {"employee_code": emp["code"], "designation": emp["title"], "required_skills": len(rows), "gaps": gaps, "current_level_0_means": "no level recorded"}


# ---- training ---------------------------------------------------------------------------------------------------------------------------------------
async def incomplete_training(ctx: HRRequestContext, *, department_code: str | None = None, overdue_only: bool = True, employee_code: str | None = None) -> dict:
    """Mandatory training not yet completed. Employee: their own. Manager: their reports. HR: everyone (optionally one department)."""
    today = clock.today()
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    async with db.session() as s, s.begin():
        if employee_code:
            emp, is_self = await _visible(s, ctx, employee_code)
            cond, p, cte = "e.id=:one", {"one": emp["id"]}, ""
        else:
            cte = _with_cte(ctx)
            cond, p = _scope_sql(ctx)
            is_self = "performance.read_all" not in perms and "performance.read_reports" not in perms
        if department_code and "performance.read_all" in perms:
            cond += " and d.code=:dc"
            p["dc"] = department_code.strip().upper()
        rows = (await s.execute(text(cte + "select e.code, g.name, t.due_date, t.status, g.id, t.id from hr.training_records t join hr.training_programs g on g.id=t.program_id join hr.employees e on e.id=t.employee_id "
                                     "left join hr.departments d on d.id=e.department_id where g.mandatory and t.status <> 'completed' and e.status in ('active','probation') and "
                                     f"({cond}) " + ("and t.due_date < :today " if overdue_only else "") + "order by t.due_date, e.code limit 300"), {**p, "today": today})).all()
        if not is_self:
            s.add(_audit(ctx, "performance.read", department_code or "scope", {"what": "mandatory_training"}))
    items = [{"employee_code": r[0], "programme": r[1], "due_date": r[2], "status": r[3], "days_overdue": max((today - r[2]).days, 0), "record_id": r[5]} for r in rows]
    return {"as_of": today, "overdue": sum(1 for i in items if i["days_overdue"] > 0), "count": len(items), "items": items, "truncated": len(items) == 300}


async def training_programmes(ctx: HRRequestContext) -> list[dict]:
    """Every programme that can be assigned, mandatory or not (skill-gap courses included)."""
    rbac.authorize(ctx, "training.assign")
    async with db.session() as s:
        rows = (await s.execute(text("select name, category, mandatory, duration_hours from hr.training_programs order by mandatory desc, category, name"))).all()
    return [{"name": r[0], "category": r[1], "mandatory": r[2], "duration_hours": r[3]} for r in rows]


async def training_report(ctx: HRRequestContext) -> dict:
    """Completion of mandatory training by programme and by department (departments under 5 people hidden). HR roles only."""
    rbac.authorize(ctx, "performance.read_all")
    today = clock.today()
    async with db.session() as s, s.begin():
        progs = (await s.execute(text("select g.name, count(*), count(*) filter (where t.status='completed'), count(*) filter (where t.status<>'completed' and t.due_date < :t) from hr.training_records t "
                                      "join hr.training_programs g on g.id=t.program_id join hr.employees e on e.id=t.employee_id where g.mandatory and e.status in ('active','probation') group by g.name order by g.name"), {"t": today})).all()
        depts = (await s.execute(text("select d.name, count(distinct e.id), count(*), count(*) filter (where t.status='completed'), count(*) filter (where t.status<>'completed' and t.due_date < :t) from hr.training_records t "
                                      "join hr.training_programs g on g.id=t.program_id join hr.employees e on e.id=t.employee_id join hr.departments d on d.id=e.department_id "
                                      "where g.mandatory and e.status in ('active','probation') group by d.name order by d.name"), {"t": today})).all()
        s.add(_audit(ctx, "performance.read", "company", {"what": "training_report"}))
    pct = lambda a, b: round(100 * a / b, 1) if b else None  # noqa: E731
    return {"as_of": today, "programmes": [{"programme": r[0], "assigned": r[1], "completed": r[2], "overdue": r[3], "completion_pct": pct(r[2], r[1])} for r in progs],
            "departments": [{"department": r[0], "employees": r[1], "assigned": r[2], "completed": r[3], "overdue": r[4], "completion_pct": pct(r[3], r[2])} for r in depts if r[1] >= rules.MIN_GROUP],
            "note": "Departments with fewer than 5 people are not shown."}


async def recommend_training(ctx: HRRequestContext, employee_code: str | None = None) -> dict:
    """Programmes that close the person's skill gaps, plus their incomplete mandatory training. Suggestions only: nothing is assigned."""
    gaps = await skill_gaps(ctx, employee_code)
    mand = await incomplete_training(ctx, overdue_only=False, employee_code=gaps["employee_code"])
    async with db.session() as s:
        emp = await _emp(s, gaps["employee_code"])
        have = {r[0] for r in await s.execute(text("select g.name from hr.training_records t join hr.training_programs g on g.id=t.program_id where t.employee_id=:e"), {"e": emp["id"]})}
        info = {r[0]: r[1] for r in await s.execute(text("select name, duration_hours from hr.training_programs"))}
    recs, unmatched = {}, []
    for g in gaps["gaps"]:
        progs = [p for p in rules.SKILL_TO_PROGRAMS.get(g["skill"], []) if p in info and p not in have]
        if not rules.SKILL_TO_PROGRAMS.get(g["skill"]):
            unmatched.append(g["skill"])
        for p in progs:
            recs.setdefault(p, []).append(f"{g['skill']}: needs level {g['required']}, has {g['current']}")
    return {"employee_code": gaps["employee_code"], "recommendations": [{"programme": p, "duration_hours": info[p], "why": "; ".join(w)} for p, w in recs.items()],
            "skills_with_no_programme": unmatched, "mandatory_to_complete": [{"programme": i["programme"], "due_date": i["due_date"], "days_overdue": i["days_overdue"]} for i in mand["items"]],
            "note": "Suggestions only. An HR executive assigns training after confirmation."}


async def assign_training(ctx: HRRequestContext, employee_code: str, programme: str, due_date: date) -> dict:
    rbac.authorize(ctx, "training.assign")
    today = clock.today()
    if not today <= due_date <= today + timedelta(days=rules.TRAINING_MAX_LEAD_DAYS):
        raise Invalid(f"The due date must be between today and {rules.TRAINING_MAX_LEAD_DAYS} days ahead.")
    async with db.session() as s, s.begin():
        emp = await _emp(s, employee_code, lock=True)
        if emp["status"] not in ("active", "probation"):
            raise Invalid(f"{emp['code']} is '{emp['status']}', not a current employee.")
        prog = (await s.execute(text("select id, name from hr.training_programs where lower(name)=lower(:n)"), {"n": (programme or "").strip()})).first()
        if not prog:
            names = [r[0] for r in await s.execute(text("select name from hr.training_programs order by name"))]
            raise NotFound("Unknown programme. Available: " + "; ".join(names))
        rec = (await s.execute(text("select status from hr.training_records where employee_id=:e and program_id=:p order by id desc limit 1"), {"e": emp["id"], "p": prog[0]})).scalar()
        if rec:
            raise Conflict(f"{emp['code']} already has '{prog[1]}' ({rec.replace('_', ' ')}).")
        rid = (await s.execute(text("insert into hr.training_records (employee_id, program_id, status, due_date, assigned_by_id) values (:e,:p,'not_started',:d,:a) returning id"),
                               {"e": emp["id"], "p": prog[0], "d": due_date, "a": ctx.employee_id})).scalar_one()
        await notifications.notify(s, emp["id"], "training", "Training assigned", f"'{prog[1]}' was assigned to you, due {due_date.isoformat()}.", f"training:{rid}")
        s.add(_audit(ctx, "training.assign", emp["code"], {"programme": prog[1], "record": rid}))
    return {"assigned": True, "record_id": rid, "employee_code": emp["code"], "programme": prog[1], "due_date": due_date}


async def update_training_record(ctx: HRRequestContext, record_id: int, status: str, completed_on: date | None = None) -> dict:
    """HR records progress or completion (people attest; the assistant has no tool for this)."""
    rbac.authorize(ctx, "training.assign")
    if status not in ("in_progress", "completed"):
        raise Invalid("Status must be in_progress or completed.")
    today = clock.today()
    done = (completed_on or today) if status == "completed" else None
    if done and done > today:
        raise Invalid("The completion date cannot be in the future.")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select t.status, e.code from hr.training_records t join hr.employees e on e.id=t.employee_id where t.id=:i for update of t"), {"i": record_id})).first()
        if not r:
            raise NotFound("Training record not found")
        if r[0] == "completed":
            raise Conflict("That record is already completed.")
        await s.execute(text("update hr.training_records set status=:s, completed_on=:c where id=:i"), {"s": status, "c": done, "i": record_id})
        s.add(_audit(ctx, "training.update", r[1], {"record": record_id, "status": status}))
    return {"record_id": record_id, "employee_code": r[1], "status": status, "completed_on": done}


# ---- PIPs ---------------------------------------------------------------------------------------------------------------------------------------------
async def pips(ctx: HRRequestContext, employee_code: str | None = None) -> dict:
    """A person's performance improvement plans: own, a report's (manager) or anyone's (HR)."""
    today = clock.today()
    async with db.session() as s, s.begin():
        emp, is_self = await _visible(s, ctx, employee_code)
        rows = (await s.execute(text("select started_on, ends_on, status, reason from hr.pips where employee_id=:e order by started_on desc"), {"e": emp["id"]})).all()
        if not is_self:
            s.add(_audit(ctx, "performance.read", emp["code"], {"what": "pip"}))
    mk = lambda r: {"started_on": r[0], "ends_on": r[1], "status": r[2], "reason": r[3], "days_left": (r[1] - today).days if r[2] == "active" else None, "review_due": r[2] == "active" and r[1] <= today}  # noqa: E731
    return {"employee_code": emp["code"], "active": [mk(r) for r in rows if r[2] == "active"], "past": [mk(r) for r in rows if r[2] != "active"]}


async def list_active_pips(ctx: HRRequestContext) -> list[dict]:
    """Every active PIP in scope (HR: all; manager: reports) with days left and whether the end date has passed."""
    today = clock.today()
    async with db.session() as s, s.begin():
        cond, p = _scope_sql(ctx)
        rows = (await s.execute(text(_with_cte(ctx) + f"select e.code, p.started_on, p.ends_on from hr.pips p join hr.employees e on e.id=p.employee_id where p.status='active' and ({cond}) order by p.ends_on"), p)).all()
        s.add(_audit(ctx, "performance.read", "scope", {"what": "active_pips"}))
    return [{"employee_code": r[0], "started_on": r[1], "ends_on": r[2], "days_left": (r[2] - today).days, "review_due": r[2] <= today} for r in rows]


async def propose_pip_update(ctx: HRRequestContext, employee_code: str, action: str, new_end_date: date | None = None) -> dict:
    """Propose completing or extending an active PIP. Only creates an approval request for the HR manager. Starting a PIP is a manual HR procedure."""
    rbac.authorize(ctx, "pip.propose")
    if action not in ("complete", "extend"):
        raise Invalid("Action must be 'complete' or 'extend'.")
    async with db.session() as s, s.begin():
        emp = await _emp(s, employee_code)
        if emp["id"] == ctx.employee_id:
            raise NotAllowed("You cannot propose changes to your own performance plan; ask another HR colleague.")
        pip = (await s.execute(text("select id, ends_on from hr.pips where employee_id=:e and status='active' order by id desc limit 1"), {"e": emp["id"]})).first()
        if not pip:
            raise Conflict(f"{emp['code']} has no active performance improvement plan.")
        if action == "extend":
            if new_end_date is None or not pip[1] < new_end_date <= pip[1] + timedelta(days=rules.PIP_MAX_EXTENSION_DAYS):
                raise Invalid(f"An extension needs a new end date after {pip[1].isoformat()} and at most {rules.PIP_MAX_EXTENSION_DAYS} days later.")
        if (await s.execute(text("select 1 from approval.requests where type='pip_update' and status='pending' and payload->>'employee_code'=:c"), {"c": emp["code"]})).first():
            raise Conflict(f"{emp['code']} already has a performance-plan change waiting for approval.")
        payload = {"employee_code": emp["code"], "pip_id": pip[0], "action": action, "current_end_date": pip[1].isoformat(), "new_end_date": new_end_date.isoformat() if action == "extend" else None}
        req = await approvals.create(s, type_="pip_update", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        s.add(_audit(ctx, "pip.propose", emp["code"], {"approval_id": req.id, "action": action}))
    return {"submitted": True, "approval_id": req.id, "status": "pending", "approver": "HR manager", "employee_code": emp["code"], "action": action}


# ---- promotions ---------------------------------------------------------------------------------------------------------------------------------------
async def propose_promotion(ctx: HRRequestContext, employee_code: str, new_designation: str, increment_pct: int, effective_date: date) -> dict:
    """Propose a one-level promotion with a percentage increment. The proposer never needs the salary: the new gross is computed at approval from the current one."""
    rbac.authorize(ctx, "promotion.propose")
    today = clock.today()
    if not today <= effective_date <= today + timedelta(days=rules.PROMOTION_MAX_LEAD_DAYS):
        raise Invalid(f"The effective date must be between today and {rules.PROMOTION_MAX_LEAD_DAYS} days ahead.")
    if not rules.INCREMENT_MIN_PCT <= increment_pct <= rules.INCREMENT_MAX_PCT:
        raise Invalid(f"The increment must be between {rules.INCREMENT_MIN_PCT}% and {rules.INCREMENT_MAX_PCT}%.")
    async with db.session() as s, s.begin():
        emp = await _emp(s, employee_code)
        if emp["id"] == ctx.employee_id:
            raise NotAllowed("You cannot propose your own promotion.")
        if "performance.read_all" not in rbac.PERMISSIONS.get(ctx.role, set()) and emp["manager_id"] != ctx.employee_id:
            raise NotFound("Employee not found")  # a manager proposes only for their direct reports
        problems = await _promotion_problems(s, emp, new_designation, increment_pct)
        if isinstance(problems, list):
            raise Invalid("Not eligible: " + "; ".join(problems))
        target = problems
        if (await s.execute(text("select 1 from approval.requests where type='promotion' and status='pending' and payload->>'employee_code'=:c"), {"c": emp["code"]})).first():
            raise Conflict(f"{emp['code']} already has a promotion waiting for approval.")
        payload = {"employee_code": emp["code"], "from_designation": emp["title"], "to_designation": target["title"], "increment_pct": increment_pct, "effective_date": effective_date.isoformat()}
        req = await approvals.create(s, type_="promotion", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        s.add(_audit(ctx, "promotion.propose", emp["code"], {"approval_id": req.id}))
    return {"submitted": True, "approval_id": req.id, "status": "pending", "approver": "HR manager", "employee_code": emp["code"], "to_designation": target["title"], "increment_pct": increment_pct,
            "effective_date": effective_date.isoformat()}


async def _promotion_problems(s: AsyncSession, emp, new_designation: str, pct: int):
    """A list of reasons the person cannot be proposed, or the target designation row when eligible. Used at proposal time and again at approval."""
    out = []
    if emp["status"] != "active":
        out.append(f"{emp['code']} is '{emp['status']}'; only confirmed (active) employees can be promoted")
    target = (await s.execute(text("select id, title, level, department_id, gross_min, gross_max from hr.designations where lower(title)=lower(:t)"), {"t": (new_designation or "").strip()})).mappings().first()
    if not target:
        titles = [r[0] for r in await s.execute(text("select title from hr.designations where department_id=:d and level=:l"), {"d": emp["department_id"], "l": emp["level"] + 1})]
        raise Invalid("Unknown designation." + (f" The next level in this department is: {', '.join(titles)}." if titles else ""))
    if target["department_id"] != emp["department_id"]:
        out.append("the new designation belongs to another department (that is a transfer, not a promotion)")
    if target["level"] != emp["level"] + 1:
        out.append("a promotion moves exactly one level up")
    if target["level"] > rules.PROMOTION_MAX_LEVEL:
        out.append("promotion to a management level is an organisational decision, not made through this request")
    last = (await s.execute(text("select max(effective_date) from hr.employment_history where employee_id=:e and event_type='promotion'"), {"e": emp["id"]})).scalar()
    since = max(emp["join_date"], last) if last else emp["join_date"]
    if (clock.today() - since).days < rules.PROMOTION_MIN_TENURE_DAYS:
        out.append(f"fewer than {rules.PROMOTION_MIN_TENURE_DAYS} days since joining or the last promotion")
    rating = (await s.execute(text("select rating from hr.performance_reviews where employee_id=:e and status='finalized' and cycle<>'PROBATION' order by cycle desc limit 1"), {"e": emp["id"]})).scalar()
    if rating is None or rating < rules.PROMOTION_MIN_RATING:
        out.append(f"the latest finalized review rating must be at least {rules.PROMOTION_MIN_RATING}")
    if (await s.execute(text("select 1 from hr.pips where employee_id=:e and status='active'"), {"e": emp["id"]})).first():
        out.append("an active performance improvement plan is open")
    if pct > 0 and (until := await holds.withheld_until(s, emp["id"], clock.today())):
        out.append(f"an increment is withheld until {until.isoformat()} (a disciplinary decision)")
    cur = (await s.execute(text("select gross from hr.salary_structures where employee_id=:e"), {"e": emp["id"]})).scalar()
    if cur is None:
        out.append("no salary record")
    else:
        new = _new_gross(cur, pct)
        if not target["gross_min"] <= new <= target["gross_max"]:
            out.append(f"that increment would put the pay outside the {target['title']} pay band; choose a different percentage or ask the HR manager")
    return out or target


def _new_gross(current: int, pct: int) -> int:
    return int(round(current * (1 + pct / 100) / rules.SALARY_ROUNDING) * rules.SALARY_ROUNDING)


# ---- approval-engine handlers ---------------------------------------------------------------------------------------------------------------------
async def _on_pip_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    pip = (await s.execute(text("select id, status, ends_on, employee_id from hr.pips where id=:i for update"), {"i": p["pip_id"]})).first()
    if not pip or pip[1] != "active" or pip[2].isoformat() != p["current_end_date"]:
        raise Conflict("The performance plan changed after this was proposed; propose again.")
    if p["action"] == "complete":
        await s.execute(text("update hr.pips set status='completed', ends_on=least(ends_on, :t) where id=:i"), {"t": clock.today(), "i": pip[0]})
        msg = "Your performance improvement plan was completed."
    else:
        await s.execute(text("update hr.pips set ends_on=:d where id=:i"), {"d": date.fromisoformat(p["new_end_date"]), "i": pip[0]})
        msg = f"Your performance improvement plan was extended to {p['new_end_date']}."
    mgr = (await s.execute(text("select manager_id from hr.employees where id=:i"), {"i": pip[3]})).scalar()
    await notifications.notify_many(s, [pip[3], mgr, req.requested_by_id], "performance", "Performance plan updated", msg, f"pip:{pip[0]}")


async def _on_promotion_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    emp = await _emp(s, p["employee_code"], lock=True)
    if emp["title"] != p["from_designation"]:
        raise Conflict(f"{emp['code']}'s designation changed since this was proposed; propose again.")
    problems = await _promotion_problems(s, emp, p["to_designation"], p["increment_pct"])
    if isinstance(problems, list):
        raise Conflict("No longer eligible: " + "; ".join(problems))
    target = problems
    eff = date.fromisoformat(p["effective_date"])
    old = (await s.execute(text("select gross from hr.salary_structures where employee_id=:e for update"), {"e": emp["id"]})).scalar()
    new = _new_gross(old, p["increment_pct"])
    basic, house, medical, conveyance = pay_rules.split_gross(new, (await pay_policy.current(s))[1].salary_structure)
    await history.record(s, emp["id"], eff, "promotion", {"designation_id": target["id"]})
    await s.execute(text("update hr.salary_structures set basic=:b, house_rent=:h, medical=:m, conveyance=:c, gross=:g, effective_from=:d where employee_id=:i"),
                    {"b": basic, "h": house, "m": medical, "c": conveyance, "g": new, "d": eff, "i": emp["id"]})
    await s.execute(text("insert into hr.salary_history (employee_id, effective_date, old_gross, new_gross, reason) values (:i,:d,:o,:n,'Promotion')"), {"i": emp["id"], "d": eff, "o": old, "n": new})
    await s.execute(text("insert into hr.employment_history (employee_id, event_type, effective_date, from_designation_id, to_designation_id, note) values (:i,'promotion',:d,:f,:t,:n)"),
                    {"i": emp["id"], "d": eff, "f": emp["designation_id"], "t": target["id"], "n": f"Promoted to {target['title']}"})
    await notifications.notify_many(s, [emp["id"], emp["manager_id"], req.requested_by_id], "performance", "Promotion approved", f"{emp['code']}'s promotion to {target['title']} was approved, effective {eff.isoformat()}.", f"employee:{emp['code']}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await notifications.notify(s, req.requested_by_id, "performance", f"Proposal {status}", f"Your {req.type.replace('_', ' ')} proposal ({req.payload.get('employee_code')}) was {status}.", None)


async def _describe(s: AsyncSession, req) -> dict:
    """The approver's view (HR manager, who may see names and pay). Pay figures are hidden from the assistant by AGENT_HIDDEN."""
    p = req.payload
    emp = await _emp(s, p["employee_code"])
    base = {"employee_code": p["employee_code"], "employee_name": emp["full_name"], "department": emp["dept"]}
    if req.type == "pip_update":
        pip = (await s.execute(text("select started_on, ends_on, status, reason from hr.pips where id=:i"), {"i": p["pip_id"]})).first()
        return {**base, "action": p["action"], "pip_started_on": pip[0].isoformat() if pip else None, "pip_ends_on": pip[1].isoformat() if pip else None, "pip_reason": pip[3] if pip else None,
                "new_end_date": p["new_end_date"], "note": "Approving completes or extends the plan. Starting a plan and any employment decision remain manual HR procedures."}
    cur = (await s.execute(text("select gross from hr.salary_structures where employee_id=:e"), {"e": emp["id"]})).scalar()
    band = (await s.execute(text("select gross_min, gross_max from hr.designations where lower(title)=lower(:t)"), {"t": p["to_designation"]})).first()
    rating = (await s.execute(text("select cycle, rating, kpi_achievement_pct from hr.performance_reviews where employee_id=:e and status='finalized' and cycle<>'PROBATION' order by cycle desc limit 1"), {"e": emp["id"]})).first()
    return {**base, "from_designation": p["from_designation"], "to_designation": p["to_designation"], "increment_pct": p["increment_pct"], "effective_date": p["effective_date"],
            "current_gross": cur, "new_gross": _new_gross(cur, p["increment_pct"]) if cur else None, "pay_band": {"min": band[0], "max": band[1]} if band else None,
            "latest_review": {"cycle": rating[0], "rating": rating[1], "kpi_achievement_pct": rating[2]} if rating else None,
            "note": "Approving changes the designation and salary record now; the new salary is used in payroll from the effective date. Eligibility is re-checked at approval."}


for _type, _approve in (("pip_update", _on_pip_approved), ("promotion", _on_promotion_approved)):
    approvals.register(_type, Handler(on_approved=_approve, on_closed=_on_closed, describe=_describe))
approvals.AGENT_HIDDEN |= {"current_gross", "new_gross", "pay_band", "pip_reason"}  # pay and plan detail are for the human approver, not the assistant
