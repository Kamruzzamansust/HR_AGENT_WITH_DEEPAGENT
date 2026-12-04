"""Review cycles: goals, self review, manager review, calibration. People's screens only; the assistant has no tool here.

A cycle goes draft -> open -> calibration -> closed.
- HR (`performance.cycle_manage`) creates a cycle and opens it. Opening creates one form per current employee, with their manager at
  that moment as the reviewer.
- While open, each person keeps weighted goals (their manager may add and update them too) and submits a self review once.
- The manager rates each report (`performance.evaluate`, scoped to forms where they are the reviewer). This is allowed after the self
  review, or after the self-review deadline if none came, and also during calibration for late reviews.
- The HR manager (`performance.calibrate`) sets each final rating, with a note when it differs from the manager's, and never their own:
  an HR manager's final rating is set by their reviewer (the person they report to). HR can move a review to another reviewer until it
  is written (the manager left or changed).
  Closing copies the final ratings into `performance_reviews`, which appraisal history and analytics already read.

Ratings are people's decisions: nothing here computes or suggests one. The employee sees the manager's part only once the cycle is closed.
"""
import re

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications

CODE = re.compile(r"^[0-9]{4}-[A-Z0-9]{2,8}$")  # e.g. 2027-H1
GOAL_STATUSES = ("active", "done", "dropped")
CURRENT = ("active", "probation")


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


def _rating(r: int) -> None:
    if not 1 <= r <= 5:
        raise Invalid("A rating is 1 to 5.")


async def _cycle(s: AsyncSession, code: str, *, lock: bool = False):
    c = (await s.execute(text("select id, code, name, period_start, period_end, self_due, manager_due, status from hr.review_cycles where code=:c"
                              + (" for update" if lock else "")), {"c": code.strip().upper()})).mappings().first()
    if not c:
        raise NotFound("Review cycle not found")
    return c


def _cycle_out(c) -> dict:
    return {"code": c["code"], "name": c["name"], "period_start": c["period_start"].isoformat(), "period_end": c["period_end"].isoformat(),
            "self_due": c["self_due"].isoformat(), "manager_due": c["manager_due"].isoformat(), "status": c["status"]}


# ---- cycles (HR) ------------------------------------------------------------------------------------------------------------
async def list_cycles(ctx: HRRequestContext) -> list[dict]:
    """HR sees every cycle with its progress; everyone else the cycles that have opened."""
    rbac.authorize(ctx, "performance.self_review")
    hr = rbac.can(ctx, "performance.cycle_manage")
    async with db.session() as s:
        rows = (await s.execute(text("select c.id, c.code, c.name, c.period_start, c.period_end, c.self_due, c.manager_due, c.status, "
                                     "count(f.id) forms, count(f.self_submitted_at) self_done, count(f.manager_submitted_at) manager_done, count(f.final_rating) calibrated "
                                     "from hr.review_cycles c left join hr.review_forms f on f.cycle_id=c.id "
                                     "where :hr or c.status <> 'draft' group by c.id order by c.period_start desc"), {"hr": hr})).mappings().all()
    return [{**_cycle_out(r), **({"forms": r["forms"], "self_done": r["self_done"], "manager_done": r["manager_done"], "calibrated": r["calibrated"]} if hr else {})}
            for r in rows]


def _check_dates(data: dict) -> None:
    if not data["period_start"] < data["period_end"]:
        raise Invalid("The period must end after it starts.")
    if not data["period_start"] <= data["self_due"] <= data["manager_due"]:
        raise Invalid("Self reviews are due inside the cycle, on or before the manager reviews.")
    if data["self_due"] < clock.today():
        raise Invalid("The self-review deadline is in the past.")


async def create_cycle(ctx: HRRequestContext, data: dict) -> dict:
    rbac.authorize(ctx, "performance.cycle_manage")
    code = data["code"].strip().upper()
    if not CODE.match(code):
        raise Invalid("The code is the year and a label, for example 2027-H1.")
    _check_dates(data)
    async with db.session() as s, s.begin():
        if (await s.execute(text("select 1 from hr.review_cycles where code=:c union all select 1 from hr.performance_reviews where cycle=:c limit 1"), {"c": code})).first():
            raise Conflict(f"{code} is already used by a review cycle or past appraisals.")
        await s.execute(text("insert into hr.review_cycles (code, name, period_start, period_end, self_due, manager_due, status, created_by_id, created_at) "
                             "values (:c,:n,:a,:b,:sd,:md,'draft',:e,:t)"),
                        {"c": code, "n": data["name"].strip(), "a": data["period_start"], "b": data["period_end"], "sd": data["self_due"], "md": data["manager_due"],
                         "e": ctx.employee_id, "t": clock.now()})
        s.add(_audit(ctx, "performance.cycle_create", code))
    return {"code": code, "status": "draft"}


async def update_cycle(ctx: HRRequestContext, code: str, data: dict) -> dict:
    """Change a draft's name and dates (the code stays). An opened cycle keeps its dates: people were told them."""
    rbac.authorize(ctx, "performance.cycle_manage")
    _check_dates(data)
    async with db.session() as s, s.begin():
        c = await _cycle(s, code, lock=True)
        if c["status"] != "draft":
            raise Conflict(f"{c['code']} is {c['status']}; only a draft can be changed.")
        await s.execute(text("update hr.review_cycles set name=:n, period_start=:a, period_end=:b, self_due=:sd, manager_due=:md where id=:c"),
                        {"n": data["name"].strip(), "a": data["period_start"], "b": data["period_end"], "sd": data["self_due"], "md": data["manager_due"], "c": c["id"]})
        s.add(_audit(ctx, "performance.cycle_update", c["code"]))
    return {"code": c["code"], "status": "draft"}


async def delete_cycle(ctx: HRRequestContext, code: str) -> dict:
    """Remove a draft (nothing hangs on it until it is opened)."""
    rbac.authorize(ctx, "performance.cycle_manage")
    async with db.session() as s, s.begin():
        c = await _cycle(s, code, lock=True)
        if c["status"] != "draft":
            raise Conflict(f"{c['code']} is {c['status']}; only a draft can be deleted.")
        await s.execute(text("delete from hr.review_cycles where id=:c"), {"c": c["id"]})
        s.add(_audit(ctx, "performance.cycle_delete", c["code"]))
    return {"code": c["code"], "status": "deleted"}


async def open_cycle(ctx: HRRequestContext, code: str) -> dict:
    """One form for every current employee who joined before the period ends; the reviewer is their manager today."""
    rbac.authorize(ctx, "performance.cycle_manage")
    async with db.session() as s, s.begin():
        c = await _cycle(s, code, lock=True)
        if c["status"] != "draft":
            raise Conflict(f"{c['code']} is {c['status']}; only a draft cycle can be opened.")
        if c["self_due"] < clock.today():
            raise Invalid("The self-review deadline has passed; change the dates first.")
        ids = (await s.execute(text("insert into hr.review_forms (cycle_id, employee_id, manager_id, status) select :c, id, manager_id, 'self_review' from hr.employees "
                                    "where status = any(:st) and join_date <= :end returning employee_id"),
                               {"c": c["id"], "st": list(CURRENT), "end": c["period_end"]})).scalars().all()
        await s.execute(text("update hr.review_cycles set status='open' where id=:c"), {"c": c["id"]})
        await notifications.notify_many(s, list(ids), "performance", f"Review cycle {c['code']} is open",
                                        f"Set your goals and send your self review by {c['self_due'].isoformat()}.", f"review:{c['code']}")
        s.add(_audit(ctx, "performance.cycle_open", c["code"], {"forms": len(ids)}))
    return {"code": c["code"], "status": "open", "forms": len(ids)}


async def start_calibration(ctx: HRRequestContext, code: str) -> dict:
    rbac.authorize(ctx, "performance.calibrate")
    async with db.session() as s, s.begin():
        c = await _cycle(s, code, lock=True)
        if c["status"] != "open":
            raise Conflict(f"{c['code']} is {c['status']}; calibration starts from an open cycle.")
        await s.execute(text("update hr.review_cycles set status='calibration' where id=:c"), {"c": c["id"]})
        s.add(_audit(ctx, "performance.cycle_calibrate", c["code"]))
    return {"code": c["code"], "status": "calibration"}


async def cycle_detail(ctx: HRRequestContext, code: str) -> dict:
    """Every form in the cycle for HR: who is where, and the spread of manager and final ratings (for calibration)."""
    rbac.authorize(ctx, "performance.cycle_manage")
    async with db.session() as s, s.begin():
        c = await _cycle(s, code)
        rows = (await s.execute(text("select f.id, e.code, e.full_name, d.name dept, m.full_name manager, f.status, f.self_rating, f.manager_rating, f.kpi_achievement_pct, "
                                     "f.final_rating, f.calibration_note, e.status emp_status from hr.review_forms f join hr.employees e on e.id=f.employee_id "
                                     "left join hr.departments d on d.id=e.department_id left join hr.employees m on m.id=f.manager_id "
                                     "where f.cycle_id=:c order by d.name nulls last, e.code"), {"c": c["id"]})).mappings().all()
        me = (await s.execute(text("select code from hr.employees where id=:i"), {"i": ctx.employee_id})).scalar()
        s.add(_audit(ctx, "performance.cycle_read", c["code"]))
    spread = {k: {str(n): sum(1 for r in rows if r[k] == n) for n in range(1, 6)} for k in ("manager_rating", "final_rating")}
    hidden = {"manager_rating": None, "kpi_achievement_pct": None, "final_rating": None, "calibration_note": None}
    forms = [{**dict(r), "own": r["code"] == me, **(hidden if r["code"] == me and c["status"] != "closed" else {})} for r in rows]  # your own outcome waits like everyone's
    return {**_cycle_out(c), "forms": forms, "rating_spread": spread}


def _finalizer_ok(ctx: HRRequestContext, employee_id: int, reviewer_id: int | None, employee_role: str | None) -> bool:
    """Who sets this person's final rating: the HR manager, except for someone who is an HR manager themselves, whose final rating
    is set by their reviewer (the person they report to); with no reviewer, another HR manager. Never oneself."""
    if employee_id == ctx.employee_id:
        return False
    if "performance.calibrate" in rbac.PERMISSIONS.get(employee_role or "", set()) and reviewer_id is not None:
        return reviewer_id == ctx.employee_id and rbac.can(ctx, "performance.evaluate")
    return rbac.can(ctx, "performance.calibrate")


async def calibrate(ctx: HRRequestContext, form_id: int, final_rating: int, note: str | None) -> dict:
    _rating(final_rating)
    note = (note or "").strip()
    async with db.session() as s, s.begin():
        f = (await s.execute(text("select f.employee_id, f.manager_rating, f.status, c.status, c.code, f.manager_id, u.role from hr.review_forms f "
                                  "join hr.review_cycles c on c.id=f.cycle_id left join hr.users u on u.employee_id=f.employee_id "
                                  "where f.id=:i for update of f"), {"i": form_id})).first()
        if not f:
            raise NotFound("Review not found")
        if not _finalizer_ok(ctx, f[0], f[5], f[6]):
            if f[0] == ctx.employee_id:
                raise NotAllowed("Someone else sets your own final rating.")
            rbac.authorize(ctx, "performance.calibrate")  # 403 for people without the permission
            raise NotAllowed("An HR manager's final rating is set by the person they report to.")
        if f[3] != "calibration":
            raise Conflict(f"Final ratings are set during calibration; {f[4]} is {f[3]}.")
        if f[1] is None and f[5] is not None:
            raise Conflict("The manager has not rated this person yet.")
        if final_rating != f[1] and len(note) < 10:  # also when nobody reviews this person (top of the organisation): the note is the only reasoning
            raise Invalid("Explain in a note why the final rating differs from the manager's, or what it rests on when nobody else reviews this person.")
        await s.execute(text("update hr.review_forms set final_rating=:r, calibration_note=:n, calibrated_by_id=:b where id=:i"),
                        {"r": final_rating, "n": note[:300] or None, "b": ctx.employee_id, "i": form_id})
        s.add(_audit(ctx, "performance.calibrate", f"review_form:{form_id}", {"changed": final_rating != f[1]}))
    return {"form_id": form_id, "final_rating": final_rating}


async def close_cycle(ctx: HRRequestContext, code: str) -> dict:
    """Every current employee's form needs a final rating. Final ratings become appraisals; forms of people who have left are withdrawn."""
    rbac.authorize(ctx, "performance.calibrate")
    async with db.session() as s, s.begin():
        c = await _cycle(s, code, lock=True)
        if c["status"] != "calibration":
            raise Conflict(f"{c['code']} is {c['status']}; only a cycle in calibration can be closed.")
        missing = (await s.execute(text("select count(*) from hr.review_forms f join hr.employees e on e.id=f.employee_id "
                                        "where f.cycle_id=:c and f.final_rating is null and e.status = any(:st)"), {"c": c["id"], "st": list(CURRENT)})).scalar_one()
        if missing:
            raise Conflict(f"{missing} review(s) still need a final rating.")
        done = (await s.execute(text("insert into hr.performance_reviews (employee_id, cycle, kpi_achievement_pct, rating, manager_comment, status) "
                                     "select employee_id, :code, coalesce(kpi_achievement_pct, 0), final_rating, coalesce(manager_comment, ''), 'finalized' "
                                     "from hr.review_forms where cycle_id=:c and final_rating is not null returning employee_id"),
                                {"c": c["id"], "code": c["code"]})).scalars().all()
        await s.execute(text("update hr.review_forms set status = case when final_rating is null then 'withdrawn' else 'finalized' end where cycle_id=:c"), {"c": c["id"]})
        await s.execute(text("update hr.review_cycles set status='closed' where id=:c"), {"c": c["id"]})
        await notifications.notify_many(s, list(done), "performance", f"Your {c['code']} review is final", "Open My review to read it.", f"review:{c['code']}")
        s.add(_audit(ctx, "performance.cycle_close", c["code"], {"finalized": len(done)}))
    return {"code": c["code"], "status": "closed", "finalized": len(done)}


# ---- the person's own review ------------------------------------------------------------------------------------------------
async def _goals(s: AsyncSession, employee_id: int, cycle_id: int) -> list[dict]:
    """The person's goals with the manager's goal each is aligned to, and the latest check-in."""
    rows = (await s.execute(text(
        "select g.id, g.title, g.measure, g.weight, g.progress, g.status, g.parent_goal_id, p.title as parent_title, "
        "(select max(k.created_at) from hr.goal_checkins k where k.goal_id=g.id) as last_checkin "
        "from hr.goals g left join hr.goals p on p.id=g.parent_goal_id where g.employee_id=:e and g.cycle_id=:c order by g.id"),
        {"e": employee_id, "c": cycle_id})).mappings().all()
    return [dict(r) | {"last_checkin": r["last_checkin"].isoformat() if r["last_checkin"] else None} for r in rows]


def _form_out(f, *, show_manager: bool) -> dict:
    out = {"form_id": f["id"], "status": f["status"], "self_rating": f["self_rating"], "self_comment": f["self_comment"],
           "self_submitted_at": f["self_submitted_at"].isoformat() if f["self_submitted_at"] else None}
    if show_manager:
        out |= {"manager_rating": f["manager_rating"], "manager_comment": f["manager_comment"], "kpi_achievement_pct": f["kpi_achievement_pct"],
                "final_rating": f["final_rating"], "calibration_note": f["calibration_note"]}
    return out


_FORM = "select f.* from hr.review_forms f join hr.review_cycles c on c.id=f.cycle_id "


async def my_review(ctx: HRRequestContext, code: str | None = None) -> dict | None:
    """The caller's form and goals in a cycle (default: the latest that has opened); None when they have none (a normal state, not an error).
    The manager's part shows once the cycle is closed."""
    rbac.authorize(ctx, "performance.self_review")
    async with db.session() as s:
        if code:
            c = await _cycle(s, code)
        else:
            c = (await s.execute(text("select c.id, c.code, c.name, c.period_start, c.period_end, c.self_due, c.manager_due, c.status from hr.review_cycles c "
                                      "join hr.review_forms f on f.cycle_id=c.id and f.employee_id=:e order by c.period_start desc limit 1"), {"e": ctx.employee_id})).mappings().first()
            if not c:
                return None
        f = (await s.execute(text(_FORM + "where c.id=:c and f.employee_id=:e"), {"c": c["id"], "e": ctx.employee_id})).mappings().first()
        if not f:
            return None
        goals = await _goals(s, ctx.employee_id, c["id"])
    return {"cycle": _cycle_out(c), **_form_out(f, show_manager=c["status"] == "closed"), "goals": goals}


async def submit_self(ctx: HRRequestContext, code: str, rating: int, comment: str) -> dict:
    rbac.authorize(ctx, "performance.self_review")
    _rating(rating)
    comment = comment.strip()
    if len(comment) < 20:
        raise Invalid("Write a few sentences about your work this period (at least 20 characters).")
    async with db.session() as s, s.begin():
        c = await _cycle(s, code)
        if c["status"] != "open":
            raise Conflict(f"Self reviews are open only while the cycle is open; {c['code']} is {c['status']}.")
        n = (await s.execute(text("update hr.review_forms set self_rating=:r, self_comment=:t, self_submitted_at=:n, status='manager_review' "
                                  "where cycle_id=:c and employee_id=:e and status='self_review'"),
                             {"r": rating, "t": comment[:1000], "n": clock.now(), "c": c["id"], "e": ctx.employee_id})).rowcount
        if not n:
            raise Conflict("Your self review is already sent, or you have no review in this cycle.")
        mgr = (await s.execute(text("select manager_id from hr.review_forms where cycle_id=:c and employee_id=:e"), {"c": c["id"], "e": ctx.employee_id})).scalar()
        await notifications.notify(s, mgr, "performance", "A self review is ready", f"A report sent their {c['code']} self review.", f"review:{c['code']}")
        s.add(_audit(ctx, "performance.self_review", c["code"]))
    return {"code": c["code"], "status": "manager_review"}


# ---- goals: the person or their reviewer ------------------------------------------------------------------------------------
async def _goal_owner(s: AsyncSession, ctx: HRRequestContext, cycle_id: int, employee_code: str | None) -> int:
    """The employee whose goals the caller may edit in this cycle: themselves, or a person whose form names the caller as reviewer."""
    if not employee_code:
        rbac.authorize(ctx, "performance.self_review")
        eid = ctx.employee_id
        cond = "f.employee_id=:e"
    else:
        rbac.authorize(ctx, "performance.evaluate")
        eid = (await s.execute(text("select id from hr.employees where code=:c"), {"c": employee_code.strip().upper()})).scalar()
        cond = "f.employee_id=:e and f.manager_id=:me"
    if not eid or not (await s.execute(text(f"select 1 from hr.review_forms f where f.cycle_id=:c and {cond}"), {"c": cycle_id, "e": eid, "me": ctx.employee_id})).first():
        raise NotFound("Review not found")
    return eid


async def save_goal(ctx: HRRequestContext, code: str, data: dict, employee_code: str | None = None, goal_id: int | None = None) -> dict:
    """Add or change a goal while the cycle is open. Active and done goals together weigh at most 100%."""
    if not 0 <= data["progress"] <= 100 or not 5 <= data["weight"] <= 100:
        raise Invalid("Progress is 0 to 100 and a goal weighs 5 to 100 percent.")
    if data["status"] not in GOAL_STATUSES:
        raise Invalid(f"Status must be one of {', '.join(GOAL_STATUSES)}.")
    async with db.session() as s, s.begin():
        c = await _cycle(s, code)
        if c["status"] != "open":
            raise Conflict(f"Goals change only while the cycle is open; {c['code']} is {c['status']}.")
        eid = await _goal_owner(s, ctx, c["id"], employee_code)
        await s.execute(text("select pg_advisory_xact_lock(hashtext('hr.goals'), :e)"), {"e": eid})  # two edits at once cannot both pass the weight check
        others = (await s.execute(text("select coalesce(sum(weight), 0) from hr.goals where employee_id=:e and cycle_id=:c and status <> 'dropped' and id <> :g"),
                                  {"e": eid, "c": c["id"], "g": goal_id or 0})).scalar_one()
        if data["status"] != "dropped" and others + data["weight"] > 100:
            raise Invalid(f"Goals would weigh {others + data['weight']}%; the total is at most 100%.")
        parent = data.get("parent_goal_id")
        if parent:
            from hr_agent.modules.performance import goals  # here: goals imports this module
            await goals.check_parent(s, eid, c["id"], parent)
        p = {"t": data["title"].strip(), "m": data["measure"].strip(), "w": data["weight"], "p": data["progress"], "st": data["status"], "n": clock.now(), "e": eid,
             "c": c["id"], "pg": parent or None}
        if goal_id is None:
            goal_id = (await s.execute(text("insert into hr.goals (employee_id, cycle_id, title, measure, weight, progress, status, created_by_id, updated_at, parent_goal_id) "
                                            "values (:e,:c,:t,:m,:w,:p,:st,:me,:n,:pg) returning id"), {**p, "me": ctx.employee_id})).scalar_one()
        elif not (await s.execute(text("update hr.goals set title=:t, measure=:m, weight=:w, progress=:p, status=:st, updated_at=:n, parent_goal_id=:pg "
                                       "where id=:g and employee_id=:e and cycle_id=:c"),
                                  {**p, "g": goal_id})).rowcount:
            raise NotFound("Goal not found")
        s.add(_audit(ctx, "performance.goal_save", f"goal:{goal_id}", {"cycle": c["code"]}))
    return {"goal_id": goal_id, "status": data["status"]}


# ---- the manager's review ---------------------------------------------------------------------------------------------------
async def team_reviews(ctx: HRRequestContext, code: str) -> list[dict]:
    """Forms where the caller is the reviewer. The report's self part shows once they have sent it."""
    rbac.authorize(ctx, "performance.evaluate")
    async with db.session() as s:
        c = await _cycle(s, code)
        rows = (await s.execute(text("select f.id, e.code, e.full_name, f.status, f.self_rating, f.manager_rating, f.final_rating, "
                                     "(select count(*) from hr.goals g where g.employee_id=f.employee_id and g.cycle_id=f.cycle_id and g.status <> 'dropped') goals "
                                     "from hr.review_forms f join hr.employees e on e.id=f.employee_id where f.cycle_id=:c and f.manager_id=:me order by e.full_name"),
                                {"c": c["id"], "me": ctx.employee_id})).mappings().all()
    return [{"form_id": r["id"], "employee_code": r["code"], "full_name": r["full_name"], "status": r["status"], "self_rating": r["self_rating"],
             "manager_rating": r["manager_rating"], "final_rating": r["final_rating"] if c["status"] == "closed" else None, "goals": r["goals"]} for r in rows]


async def form(ctx: HRRequestContext, form_id: int) -> dict:
    """One review for its reviewer or HR. HR reads are audited. A reviewer sees the final rating once the cycle closes, unless they set it."""
    if not rbac.can(ctx, "performance.cycle_manage"):
        rbac.authorize(ctx, "performance.evaluate")
    async with db.session() as s, s.begin():
        f = (await s.execute(text("select f.*, c.code cycle_code, c.status cycle_status, c.self_due, e.code emp_code, e.full_name, u.role emp_role from hr.review_forms f "
                                  "join hr.review_cycles c on c.id=f.cycle_id join hr.employees e on e.id=f.employee_id left join hr.users u on u.employee_id=f.employee_id "
                                  "where f.id=:i"), {"i": form_id})).mappings().first()
        reviewer = f is not None and f["manager_id"] == ctx.employee_id and f["employee_id"] != ctx.employee_id and rbac.can(ctx, "performance.evaluate")
        hr = rbac.can(ctx, "performance.cycle_manage")
        if not f or not (reviewer or (hr and f["employee_id"] != ctx.employee_id)):
            raise NotFound("Review not found")
        goals = await _goals(s, f["employee_id"], f["cycle_id"])
        if not reviewer:
            s.add(_audit(ctx, "performance.read_form", f"review_form:{form_id}"))
    out = {"cycle": f["cycle_code"], "cycle_status": f["cycle_status"], "self_due": f["self_due"].isoformat(), "employee_code": f["emp_code"], "full_name": f["full_name"],
           **_form_out(f, show_manager=True), "goals": goals, "reviewer": reviewer, "has_reviewer": f["manager_id"] is not None}
    finalizer = _finalizer_ok(ctx, f["employee_id"], f["manager_id"], f["emp_role"])
    out["can_finalize"] = finalizer and f["cycle_status"] == "calibration" and (f["manager_rating"] is not None or f["manager_id"] is None)
    if not hr and not finalizer and f["cycle_status"] != "closed":
        out |= {"final_rating": None, "calibration_note": None}
    if f["self_submitted_at"] is None:  # a draft self review is the person's own until they send it
        out |= {"self_rating": None, "self_comment": None}
    return out


async def submit_manager(ctx: HRRequestContext, form_id: int, rating: int, kpi_pct: int, comment: str) -> dict:
    rbac.authorize(ctx, "performance.evaluate")
    _rating(rating)
    if not 0 <= kpi_pct <= 150:
        raise Invalid("KPI achievement is 0 to 150 percent.")
    comment = comment.strip()
    if len(comment) < 20:
        raise Invalid("Explain the rating with job-related examples (at least 20 characters).")
    async with db.session() as s, s.begin():
        f = (await s.execute(text("select f.employee_id, f.manager_id, f.status, c.status, c.self_due, c.code from hr.review_forms f join hr.review_cycles c on c.id=f.cycle_id "
                                  "where f.id=:i for update of f"), {"i": form_id})).first()
        if not f or f[1] != ctx.employee_id or f[0] == ctx.employee_id:
            raise NotFound("Review not found")
        if f[3] not in ("open", "calibration"):
            raise Conflict(f"{f[5]} is {f[3]}; manager reviews are closed.")
        if f[2] == "self_review" and clock.today() <= f[4]:
            raise Conflict(f"Wait for the self review, or until the deadline ({f[4].isoformat()}) passes.")
        if f[2] not in ("self_review", "manager_review"):
            raise Conflict("You have already sent this review.")
        await s.execute(text("update hr.review_forms set manager_rating=:r, kpi_achievement_pct=:k, manager_comment=:t, manager_submitted_at=:n, status='calibration' where id=:i"),
                        {"r": rating, "k": kpi_pct, "t": comment[:1000], "n": clock.now(), "i": form_id})
        s.add(_audit(ctx, "performance.manager_review", f"review_form:{form_id}"))
    return {"form_id": form_id, "status": "calibration"}


async def set_reviewer(ctx: HRRequestContext, form_id: int, reviewer_code: str) -> dict:
    """HR moves a review to another reviewer (the manager left or changed) until that review is written."""
    rbac.authorize(ctx, "performance.cycle_manage")
    async with db.session() as s, s.begin():
        f = (await s.execute(text("select f.employee_id, f.manager_submitted_at, c.status, c.code from hr.review_forms f join hr.review_cycles c on c.id=f.cycle_id "
                                  "where f.id=:i for update of f"), {"i": form_id})).first()
        if not f:
            raise NotFound("Review not found")
        if f[0] == ctx.employee_id:
            raise NotAllowed("Someone else in HR changes your own reviewer.")
        if f[2] not in ("open", "calibration") or f[1] is not None:
            raise Conflict("The reviewer can change only before the manager review is written, while the cycle runs.")
        new = (await s.execute(text("select id from hr.employees where code=:c and status = any(:st)"), {"c": reviewer_code.strip().upper(), "st": list(CURRENT)})).scalar()
        if new is None or new == f[0]:
            raise Invalid("The reviewer must be a current employee other than the person reviewed.")
        await s.execute(text("update hr.review_forms set manager_id=:m where id=:i"), {"m": new, "i": form_id})
        await notifications.notify(s, new, "performance", "A review was assigned to you", f"You now write a {f[3]} review. Open My review.", f"review:{f[3]}")
        s.add(_audit(ctx, "performance.set_reviewer", f"review_form:{form_id}", {"reviewer": reviewer_code.strip().upper()}))
    return {"form_id": form_id, "status": "reassigned"}
