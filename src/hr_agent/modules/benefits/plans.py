"""Benefit plans and enrolment (stage S3). People only: the assistant has no tool here.

- Plans (`payroll.policy`, the HR manager): health insurance (the employee and verified dependants), life insurance (the employee, with
  nominees whose shares add up to 100) and allowance schemes (a fixed monthly allowance paid with salary, taxable). A plan's
  `employee_share` is BDT a month per person covered, deducted from salary (0: the company pays). Plans are never edited: close one and
  add another, so any month can be worked out again.
- Enrolment: inside the enrolment window the HR manager opens, a person enrols, changes (for example adds a dependant) or leaves a plan
  at once. Outside it, a life event (marriage, birth: say which) or joining in the last `JOINER_DAYS` days allows a change, which the
  HR manager approves (an HR manager's own goes to their reporting manager). Leaving outside the window is a life event too.
- Coverage runs from the next open payroll month; a change ends the old enrolment the month before. Payroll reads `month_lines`:
  `benefit_premium` (a deduction) and `benefit_allowance` (taxable pay) for everyone in the run. A leaver is in no run after leaving,
  so nothing is charged or paid after that.
- Nominee names and life-event notes are personal: hidden from the assistant (`enrolment_details`).
"""
import json
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import adjustments
from hr_agent.modules.payroll.compensation import _approver

KINDS = ("health", "life", "allowance")
JOINER_DAYS = 30
MAX_WINDOW_DAYS = 62
MAX_NOMINEES = 5


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


def _ym(y: int, m: int) -> int:
    return y * 12 + m - 1


def _from_ym(n: int) -> tuple[int, int]:
    return n // 12, n % 12 + 1


# ---- payroll ------------------------------------------------------------------------------------------------------------------------------
async def month_lines(s: AsyncSession, year: int, month: int, ids: list[int]) -> dict[int, list[tuple[str, int]]]:
    """Premium deductions and allowances for (year, month), per employee, from the enrolments covering that month."""
    out: dict[int, list[tuple[str, int]]] = {}
    n = _ym(year, month)
    for eid, kind, share, allowance, deps in await s.execute(text(
            "select e.employee_id, p.kind, p.employee_share, p.allowance, jsonb_array_length(e.dependant_ids) from hr.benefit_enrolments e "
            "join hr.benefit_plans p on p.id=e.plan_id where e.status in ('active','ended') and e.action='join' and e.employee_id = any(:ids) "
            "and e.start_year * 12 + e.start_month - 1 <= :n and (e.end_year is null or e.end_year * 12 + e.end_month - 1 >= :n)"),
            {"ids": ids, "n": n}):
        if kind == "allowance" and allowance:
            out.setdefault(eid, []).append(("benefit_allowance", allowance))
        elif kind != "allowance" and share:
            out.setdefault(eid, []).append(("benefit_premium", share * (1 + (deps if kind == "health" else 0))))
    return out


# ---- plans and window (HR manager) -------------------------------------------------------------------------------------------------------
async def _window(s: AsyncSession, on: date) -> tuple[date, date] | None:
    r = (await s.execute(text("select opens_on, closes_on from hr.benefit_windows where opens_on <= :d and closes_on >= :d order by id desc limit 1"),
                         {"d": on})).first()
    return (r[0], r[1]) if r else None


def _plan(r) -> dict:
    return {"id": r[0], "name": r[1], "kind": r[2], "employee_share": r[3], "allowance": r[4], "description": r[5], "active": r[6]}


_PLAN = "select id, name, kind, employee_share, allowance, description, active from hr.benefit_plans "


async def add_plan(ctx: HRRequestContext, name: str, kind: str, employee_share: int, allowance: int, description: str) -> dict:
    rbac.authorize(ctx, "payroll.policy")
    name, description = " ".join((name or "").split()), " ".join((description or "").split())
    if kind not in KINDS:
        raise Invalid(f"Kind is one of: {', '.join(KINDS)}.")
    if not 3 <= len(name) <= 80 or len(description) > 300:
        raise Invalid("Give a plan name (3 to 80 characters) and at most 300 characters of description.")
    if kind == "allowance":
        if not 1 <= allowance <= 1_000_000 or employee_share:
            raise Invalid("An allowance scheme pays a monthly allowance (1 to 1,000,000 BDT) and has no employee share.")
    elif allowance or not 0 <= employee_share <= 1_000_000:
        raise Invalid("An insurance plan has a monthly employee share per person covered (0 to 1,000,000 BDT) and no allowance.")
    async with db.session() as s, s.begin():
        if (await s.execute(text("select 1 from hr.benefit_plans where lower(name)=lower(:n) and active"), {"n": name})).first():
            raise Conflict("An open plan already has that name.")
        pid = (await s.execute(text("insert into hr.benefit_plans (name, kind, employee_share, allowance, description, active, created_by_id, created_at) "
                                    "values (:n,:k,:sh,:al,:d,true,:b,:t) returning id"),
                               {"n": name, "k": kind, "sh": employee_share, "al": allowance, "d": description, "b": ctx.employee_id, "t": clock.now()})).scalar_one()
        s.add(_audit(ctx, "benefits.plan_add", f"benefit_plan:{pid}", {"kind": kind, "employee_share": employee_share, "allowance": allowance}))
    return {"id": pid, "name": name, "kind": kind, "employee_share": employee_share, "allowance": allowance, "description": description, "active": True}


async def close_plan(ctx: HRRequestContext, plan_id: int) -> dict:
    """No new enrolments; everyone in it is covered until the month before the next open payroll month."""
    rbac.authorize(ctx, "payroll.policy")
    pending = ("select id from approval.requests where type='benefit_enrolment' and status='pending' and (payload->>'plan_id')::int=:p "
               "order by id for update")
    async with db.session() as s, s.begin():
        # lock order as in an approval (request, then plan, then enrolments), so a decision and a close never deadlock
        await s.execute(text(pending), {"p": plan_id})
        if not (await s.execute(text("update hr.benefit_plans set active=false where id=:i and active"), {"i": plan_id})).rowcount:
            raise NotFound("No open plan with that id")
        y, m = _from_ym(_ym(*await adjustments.next_open_month(s)) - 1)
        rows = (await s.execute(text("update hr.benefit_enrolments set status='ended', end_year=:y, end_month=:m where plan_id=:p and status='active' "
                                     "returning employee_id, start_year * 12 + start_month - 1"), {"y": y, "m": m, "p": plan_id})).all()
        ended, started = [r[0] for r in rows], {r[0] for r in rows if r[1] <= _ym(y, m)}
        # again for a request made while this waited for the plan; one a decision holds is skipped: that decision waits for the plan,
        # then finds it closed and refuses, and the approver rejects the request
        for r in (await s.execute(text(pending.replace("for update", "for update skip locked")), {"p": plan_id})).scalars().all():
            await approvals.close(s, await s.get(ApprovalRequest, r), "cancelled", reason="The plan was closed.")
        for eid in set(ended):
            what = f"cover ends after {y}-{m:02d}" if eid in started else "your cover will not start"
            await notifications.notify(s, eid, "benefits", "Benefit plan closed", f"A benefit plan you were in was closed; {what}.", f"benefit_plan:{plan_id}")
        s.add(_audit(ctx, "benefits.plan_close", f"benefit_plan:{plan_id}", {"people": len(set(ended))}))
    return {"id": plan_id, "active": False, "people_ended": len(set(ended))}


async def open_window(ctx: HRRequestContext, opens_on: date, closes_on: date) -> dict:
    rbac.authorize(ctx, "payroll.policy")
    if closes_on < opens_on or (closes_on - opens_on).days > MAX_WINDOW_DAYS:
        raise Invalid(f"A window closes after it opens and lasts at most {MAX_WINDOW_DAYS} days.")
    if closes_on < clock.today():
        raise Invalid("The window would already be over.")
    async with db.session() as s, s.begin():
        await s.execute(text("select pg_advisory_xact_lock(hashtext('hr.benefit_windows'))"))  # two managers opening at once cannot both pass the overlap check
        if (await s.execute(text("select 1 from hr.benefit_windows where opens_on <= :b and closes_on >= :a and closes_on >= opens_on"), {"a": opens_on, "b": closes_on})).first():
            raise Conflict("Another enrolment window overlaps these dates.")
        wid = (await s.execute(text("insert into hr.benefit_windows (opens_on, closes_on, opened_by_id, created_at) values (:a,:b,:e,:t) returning id"),
                               {"a": opens_on, "b": closes_on, "e": ctx.employee_id, "t": clock.now()})).scalar_one()
        s.add(_audit(ctx, "benefits.window_open", f"benefit_window:{wid}", {"opens_on": opens_on.isoformat(), "closes_on": closes_on.isoformat()}))
    return {"id": wid, "opens_on": opens_on.isoformat(), "closes_on": closes_on.isoformat()}


async def windows(ctx: HRRequestContext) -> list[dict]:
    """The window open now and any scheduled ones (the HR manager's view)."""
    rbac.authorize(ctx, "payroll.policy")
    async with db.session() as s:
        rows = (await s.execute(text("select id, opens_on, closes_on from hr.benefit_windows where closes_on >= :d and closes_on >= opens_on "
                                     "order by opens_on"), {"d": clock.today()})).all()
    today = clock.today()
    return [{"id": r[0], "opens_on": r[1].isoformat(), "closes_on": r[2].isoformat(), "open_now": r[1] <= today} for r in rows]


async def close_window(ctx: HRRequestContext, window_id: int) -> dict:
    """Close an open window now (it ran until yesterday) or cancel a scheduled one; the row stays as history."""
    rbac.authorize(ctx, "payroll.policy")
    today = clock.today()
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select opens_on, closes_on from hr.benefit_windows where id=:i for update"), {"i": window_id})).first()
        if r is None or r[1] < today or r[1] < r[0]:
            raise NotFound("No open or scheduled window with that id")
        closes = max(r[0], today) - timedelta(days=1)  # before it opens: cancelled
        await s.execute(text("update hr.benefit_windows set closes_on=:c where id=:i"), {"c": closes, "i": window_id})
        s.add(_audit(ctx, "benefits.window_close", f"benefit_window:{window_id}", {"was": r[1].isoformat(), "now": closes.isoformat()}))
    return {"id": window_id, "opens_on": r[0].isoformat(), "closes_on": closes.isoformat(), "open_now": False}


# ---- employees ----------------------------------------------------------------------------------------------------------------------------
_ENROL = ("select e.id, p.id, p.name, p.kind, e.dependant_ids, e.nominees, e.reason, e.status, e.start_year, e.start_month, e.end_year, e.end_month, "
          "p.employee_share, p.allowance, x.code, x.full_name, e.action from hr.benefit_enrolments e join hr.benefit_plans p on p.id=e.plan_id "
          "join hr.employees x on x.id=e.employee_id ")


def _enrolment(r, *, private: bool = True) -> dict:
    deps, join = len(r[4] or []), r[16] == "join"  # a leave row is a marker that ends cover: it costs and pays nothing
    out = {"id": r[0], "plan_id": r[1], "plan": r[2], "kind": r[3], "action": r[16], "dependants": deps, "reason": r[6], "status": r[7],
           "starts": f"{r[8]}-{r[9]:02d}" if r[8] else None, "ends": f"{r[10]}-{r[11]:02d}" if r[10] else None,
           "monthly_deduction": r[12] * (1 + (deps if r[3] == "health" else 0)) if join and r[3] != "allowance" else 0,
           "monthly_allowance": r[13] if join and r[3] == "allowance" else 0, "employee_code": r[14], "employee_name": r[15]}
    if private:
        out |= {"dependant_ids": list(r[4] or []), "nominees": list(r[5] or [])}
    return out


async def mine(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s:
        w = await _window(s, clock.today())
        plans = (await s.execute(text(_PLAN + "where active order by kind, name"))).all()
        rows = (await s.execute(text(_ENROL + "where e.employee_id=:e order by e.created_at desc, e.id desc limit 50"), {"e": ctx.employee_id})).all()
        join = (await s.execute(text("select join_date from hr.employees where id=:i"), {"i": ctx.employee_id})).scalar()
    return {"window": {"opens_on": w[0].isoformat(), "closes_on": w[1].isoformat()} if w else None,
            "new_joiner_until": (join + timedelta(days=JOINER_DAYS)).isoformat() if join and join + timedelta(days=JOINER_DAYS) >= clock.today() else None,
            "plans": [_plan(r) for r in plans], "enrolments": [_enrolment(r) for r in rows]}


def _nominees(raw: list[dict]) -> list[dict]:
    out = []
    for n in raw or []:
        name, relation = " ".join(str(n.get("name", "")).split()), " ".join(str(n.get("relation", "")).split())
        share = n.get("share")
        if not 2 <= len(name) <= 120 or not 2 <= len(relation) <= 30 or not isinstance(share, int) or not 1 <= share <= 100:
            raise Invalid("Each nominee needs a name, a relation and a whole-number share from 1 to 100.")
        out.append({"name": name, "relation": relation, "share": share})
    if not 1 <= len(out) <= MAX_NOMINEES or sum(n["share"] for n in out) != 100:
        raise Invalid(f"Name 1 to {MAX_NOMINEES} nominees whose shares add up to 100.")
    return out


async def enrol(ctx: HRRequestContext, plan_id: int, dependant_ids: list[int] | None, nominees: list[dict] | None, life_event: str | None) -> dict:
    """Join a plan, or change cover in one (the new enrolment replaces the old from its first month)."""
    return await _request(ctx, plan_id, "join", dependant_ids or [], nominees or [], life_event)


async def leave_plan(ctx: HRRequestContext, plan_id: int, life_event: str | None) -> dict:
    return await _request(ctx, plan_id, "leave", [], [], life_event)


async def _request(ctx: HRRequestContext, plan_id: int, action: str, dependant_ids: list[int], nominees: list[dict], life_event: str | None) -> dict:
    rbac.authorize(ctx, "benefits.self")
    eid = ctx.employee_id
    note = " ".join((life_event or "").split()) or None
    async with db.session() as s, s.begin():
        emp = (await s.execute(text("select code, join_date, exit_date, status from hr.employees where id=:i for update"), {"i": eid})).one()
        if emp[2] is not None or emp[3] == "onboarding":
            raise Invalid("Benefit enrolment is for current staff who are not leaving.")
        plan = (await s.execute(text(_PLAN + "where id=:i for share"), {"i": plan_id})).first()  # a close waits for this, or this sees it
        if plan is None or (action == "join" and not plan[6]):
            raise NotFound("No open plan with that id")
        kind = plan[2]
        current = (await s.execute(text("select id from hr.benefit_enrolments where employee_id=:e and plan_id=:p and status='active'"),
                                   {"e": eid, "p": plan_id})).scalar()
        if action == "leave" and current is None:
            raise Invalid("You are not in this plan.")
        if (await s.execute(text("select 1 from hr.benefit_enrolments where employee_id=:e and plan_id=:p and status='pending'"), {"e": eid, "p": plan_id})).first():
            raise Conflict("You already have a change to this plan waiting for approval.")
        deps, noms = [], []
        if action == "join":
            if kind == "health":
                deps = sorted(set(dependant_ids))
                if deps and len((await s.execute(text("select id from hr.dependants where id = any(:d) and employee_id=:e and status='verified'"),
                                                 {"d": deps, "e": eid})).all()) != len(deps):
                    raise Invalid("Cover only dependants HR has verified.")
            elif dependant_ids:
                raise Invalid("Only a health plan covers dependants.")
            if kind == "life":
                noms = _nominees(nominees)
            elif nominees:
                raise Invalid("Only a life plan has nominees.")
        today = clock.today()
        if await _window(s, today):
            reason = "window"
        elif action == "join" and current is None and emp[1] + timedelta(days=JOINER_DAYS) >= today:
            reason = "joiner"
        elif note and len(note) >= 5:
            reason = "life_event"
        else:
            raise Invalid("Outside the enrolment window, say which life event (marriage, birth, ...) allows the change; HR approves it.")
        reason = "leave" if action == "leave" and reason != "window" else reason
        rid = (await s.execute(text("insert into hr.benefit_enrolments (employee_id, plan_id, dependant_ids, nominees, action, reason, event_note, status, created_at) "
                                    "values (:e,:p,cast(:d as jsonb),cast(:n as jsonb),:a,:r,:x,'pending',:t) returning id"),
                               {"e": eid, "p": plan_id, "d": json.dumps(deps), "n": json.dumps(noms), "a": action, "r": reason, "x": note, "t": clock.now()})).scalar_one()
        payload = {"enrolment_id": rid, "employee_code": emp[0], "plan_id": plan_id, "action": action, "dependants": len(deps)}
        if reason == "window":  # inside the window: no approval
            await _activate(s, rid, eid, plan_id, action)
            out = {"enrolment_id": rid, "status": "active" if action == "join" else "ended", "approval_id": None, "approver": None}
        else:
            approver = await _approver(s, eid)
            req = await approvals.create(s, type_="benefit_enrolment", payload=payload, requested_by_id=eid, required_role="hr_manager", approver_id=approver)
            await s.execute(text("update hr.benefit_enrolments set approval_id=:r where id=:i"), {"r": req.id, "i": rid})
            out = {"enrolment_id": rid, "status": "pending", "approval_id": req.id, "approver": "their reporting manager" if approver else "HR manager"}
        s.add(_audit(ctx, f"benefits.enrol_{action}", f"benefit_enrolment:{rid}", {"plan_id": plan_id, "reason": reason, "dependants": len(deps)}))
    return out


async def _activate(s: AsyncSession, rid: int, eid: int, plan_id: int, action: str) -> tuple[int, int]:
    """From the next open payroll month: end the person's current enrolment in the plan the month before, start the new one (a join)."""
    y, m = await adjustments.next_open_month(s)
    py, pm = _from_ym(_ym(y, m) - 1)
    await s.execute(text("update hr.benefit_enrolments set status='ended', end_year=:y, end_month=:m where employee_id=:e and plan_id=:p and status='active'"),
                    {"y": py, "m": pm, "e": eid, "p": plan_id})
    # a cover that has not started yet (started this same open month) simply ends before it began: it is never charged
    if action == "join":
        await s.execute(text("update hr.benefit_enrolments set status='active', start_year=:y, start_month=:m, decided_at=:t where id=:i"),
                        {"y": y, "m": m, "t": clock.now(), "i": rid})
    else:
        await s.execute(text("update hr.benefit_enrolments set status='ended', start_year=:y, start_month=:m, end_year=:py, end_month=:pm, decided_at=:t where id=:i"),
                        {"y": y, "m": m, "py": py, "pm": pm, "t": clock.now(), "i": rid})
    return y, m


async def cancel(ctx: HRRequestContext, enrolment_id: int) -> dict:
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s, s.begin():
        ap = (await s.execute(text("select id from approval.requests where type='benefit_enrolment' and status='pending' "
                                   "and (payload->>'enrolment_id')::int=:i and requested_by_id=:e for update"), {"i": enrolment_id, "e": ctx.employee_id})).first()
        if ap is None:
            raise Conflict("No pending enrolment change with that id was found for you.")
        await approvals.close(s, await s.get(ApprovalRequest, ap[0]), "cancelled")
        s.add(_audit(ctx, "benefits.enrol_cancel", f"benefit_enrolment:{enrolment_id}"))
    return {"enrolment_id": enrolment_id, "status": "cancelled"}


async def listing(ctx: HRRequestContext, plan_id: int | None = None) -> list[dict]:
    """HR: who is in which plan (counts only: dependants and nominees stay with the person)."""
    rbac.authorize(ctx, "benefits.manage")
    hide = "" if ctx.role == "hr_manager" else \
        "and not exists (select 1 from hr.users u where u.employee_id=e.employee_id and u.role='hr_manager') "  # as for claims and loans
    async with db.session() as s:
        rows = (await s.execute(text(_ENROL + "where (cast(:p as int) is null or e.plan_id=:p) and e.status in ('active','pending') " + hide +
                                     "order by x.code, p.name limit 500"), {"p": plan_id})).all()
    return [_enrolment(r, private=False) for r in rows]


async def plans(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "benefits.self")
    async with db.session() as s:
        return [_plan(r) for r in (await s.execute(text(_PLAN + "order by active desc, kind, name"))).all()]


# ---- approval-engine handler: benefit_enrolment ---------------------------------------------------------------------------------------------
async def _lock(s: AsyncSession, req) -> tuple:
    p = req.payload
    row = (await s.execute(text("select e.employee_id, e.plan_id, e.status, x.code, jsonb_array_length(e.dependant_ids), e.reason from hr.benefit_enrolments e "
                                "join hr.employees x on x.id=e.employee_id where e.id=:i for update of e"), {"i": p["enrolment_id"]})).first()
    if row is None:
        raise DomainError("enrolment no longer exists")
    if (row[3], row[1], row[4]) != (p["employee_code"], p["plan_id"], p["dependants"]):
        raise Conflict("The enrolment does not match the approval request")
    if row[2] != "pending":
        raise Conflict(f"The enrolment is already {row[2]}")
    return row


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    # lock order as close_plan: request (the engine), plan, enrolment, employee; a close waits for this decision or this sees it
    active = (await s.execute(text("select active from hr.benefit_plans where id=:i for share"), {"i": p["plan_id"]})).scalar()
    eid, plan_id, *_ = await _lock(s, req)
    if approver_id == eid:
        raise NotAllowed("You cannot approve your own benefit change.")
    leaving = (await s.execute(text("select exit_date from hr.employees where id=:i for update"), {"i": eid})).scalar()
    if p["action"] == "leave" and not (await s.execute(text("select 1 from hr.benefit_enrolments where employee_id=:e and plan_id=:p and status='active'"),
                                                        {"e": eid, "p": plan_id})).first():
        raise Conflict("This person's cover in the plan has already ended (the plan was closed); reject the request.")
    if p["action"] == "join":
        if leaving is not None:
            raise Conflict("This person is leaving; reject the enrolment.")
        if not active:
            raise Conflict("The plan is closed; reject the enrolment.")
        if (await s.execute(text("select 1 from hr.benefit_enrolments e, jsonb_array_elements_text(e.dependant_ids) d(id) where e.id=:i "
                                 "and not exists (select 1 from hr.dependants x where x.id=d.id::int and x.status='verified')"), {"i": p["enrolment_id"]})).first():
            raise Conflict("A dependant on this enrolment is no longer registered; reject it.")
    started = p["action"] == "join" or (await s.execute(text(  # a leave of cover that has not begun yet: it simply never starts
        "select 1 from hr.benefit_enrolments where employee_id=:e and plan_id=:p and status='active' and start_year * 12 + start_month - 1 < :n"),
        {"e": eid, "p": plan_id, "n": _ym(*await adjustments.next_open_month(s))})).first()
    y, m = await _activate(s, p["enrolment_id"], eid, plan_id, p["action"])
    end = "{}-{:02d}".format(*_from_ym(_ym(y, m) - 1))
    text_ = f"Cover starts {y}-{m:02d}." if p["action"] == "join" else f"Cover ends after {end}." if started else "Your cover will not start."
    await notifications.notify(s, eid, "benefits", "Benefit change approved", text_, f"benefit_enrolment:{p['enrolment_id']}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    eid, *_ = await _lock(s, req)
    await s.execute(text("update hr.benefit_enrolments set status=:st, decided_at=:t where id=:i"), {"st": status, "t": clock.now(), "i": req.payload["enrolment_id"]})
    if status != "cancelled":
        await notifications.notify(s, eid, "benefits", f"Benefit change {status}", f"Your benefit plan change was {status}.", f"benefit_enrolment:{req.payload['enrolment_id']}")


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    r = (await s.execute(text(_ENROL + "where e.id=:i"), {"i": p["enrolment_id"]})).first()
    if r is None:
        return {"summary": "Benefit enrolment (record missing)"}
    x = _enrolment(r)
    note = (await s.execute(text("select event_note from hr.benefit_enrolments where id=:i"), {"i": p["enrolment_id"]})).scalar()
    return {"employee_code": x["employee_code"], "employee_name": x["employee_name"], "plan": x["plan"], "plan_kind": x["kind"],
            "change": "join or change cover" if p["action"] == "join" else "leave the plan", "reason": x["reason"].replace("_", " "),
            "enrolment_details": {"life_event": note, "dependants_covered": x["dependants"], "nominees": len(x["nominees"]),
                                  "monthly_deduction": x["monthly_deduction"], "monthly_allowance": x["monthly_allowance"]},
            "note": "Cover changes from the next open payroll month."}


approvals.register("benefit_enrolment", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
