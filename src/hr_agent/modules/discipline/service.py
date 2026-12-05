"""Disciplinary cases (stage S4), following the Labour Act 2006 steps (s.23-24). People only: the assistant has no tool here and never sees a case.

Steps: a line manager reports a direct report (`report`) or the HR manager opens a case (`open_case`); the HR manager assigns an enquiry
officer (`assign`: an HR colleague, not the person or whoever raised it); the HR manager or the officer issues the show-cause charge
(`charge`: a PDF the person signs for receipt, `modules/signatures` kind `charge`, with a reply window of at least `reply_days`); the person
replies (`reply`); the HR manager may suspend them while the enquiry runs (`suspend`, at most `suspension_max_days`); the officer schedules
the hearing (`schedule_hearing`, at least `hearing_notice_days` ahead and after the reply window) and files the enquiry report
(`file_report`); the HR manager decides (`decide`). A dismissal opens a termination that another HR manager approves
(`lifecycle/terminations.from_discipline`). The HR manager can close a case with no action at any point before the decision.

Who sees what: the HR managers (never a case about themselves) and the assigned officer read the file; the person sees only their charge,
their reply, the hearing, any suspension and the outcome (`mine`); whoever reported it sees only that it is open or closed (`my_reports`).
Free text is encrypted at rest; notifications never carry case details. The timelines are policy data (`hr.discipline_policy`), with
placeholder defaults until legal confirms them. Not built: the subsistence allowance during suspension (payroll), applying a demotion or a
withheld increment (HR does it through the existing promotion and pay-revision flows), appeals.
"""
import contextlib
from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, crypto, db, rbac, storage
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.employees import history
from hr_agent.modules.knowledge.letters import COMPANY
from hr_agent.modules.letters import pdf
from hr_agent.modules.lifecycle import terminations
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import compensation
from hr_agent.modules.payroll import policy as pay_policy
from hr_agent.modules.payroll import rules as pay_rules
from hr_agent.modules.signatures import service as signatures

OUTCOMES = ("no_action", "warning", "censure", "withheld_increment", "suspension", "demotion", "dismissal")
MIN_REPLY_DAYS = 7  # Labour Act s.24(1)(b): at least seven days to explain; confirm with legal
DEFAULTS = {"reply_days": 7, "hearing_notice_days": 3, "suspension_max_days": 60, "penalty_suspension_max_days": 7, "appeal_days": 30, "increment_hold_max_months": 12}
SEVERITY = {o: i for i, o in enumerate(OUTCOMES)}  # an appeal may only reduce an outcome
REDUCED_TO = ("warning", "censure")  # what an appeal may reduce an outcome to (no_action is "overturned")
_TEXT = (20, 4000)


def _audit(ctx: HRRequestContext, action: str, cid: int, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=f"disciplinary_case:{cid}", status="ok", meta=meta)


def _text(v: str, what: str) -> str:
    v = (v or "").strip()
    if not _TEXT[0] <= len(v) <= _TEXT[1]:
        raise Invalid(f"{what} is {_TEXT[0]} to {_TEXT[1]:,} characters.")
    return v


async def _event(s: AsyncSession, cid: int, actor: int | None, step: str, note: str | None = None) -> None:
    await s.execute(text("insert into hr.disciplinary_events (case_id, actor_id, step, note, at) values (:c,:a,:s,:n,:t)"),
                    {"c": cid, "a": actor, "s": step, "n": crypto.encrypt(note) if note else None, "t": clock.now()})


# ---- policy ------------------------------------------------------------------------------------------------------------------------------------------
LIMITS = {"reply_days": (MIN_REPLY_DAYS, 30), "hearing_notice_days": (1, 30), "suspension_max_days": (1, 90), "penalty_suspension_max_days": (1, 30),
          "appeal_days": (7, 90), "increment_hold_max_months": (1, 36)}


async def _rules(s: AsyncSession) -> dict:
    r = (await s.execute(text(f"select {', '.join(DEFAULTS)} from hr.discipline_policy where id=1"))).first()
    return dict(zip(DEFAULTS, r)) if r else dict(DEFAULTS)


async def get_policy(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "discipline.enquire")
    async with db.session() as s:
        return await _rules(s)


async def set_policy(ctx: HRRequestContext, **values: int) -> dict:
    rbac.authorize(ctx, "discipline.manage")
    if set(values) != set(DEFAULTS):
        raise Invalid(f"Give all of: {', '.join(DEFAULTS)}.")
    for k, (lo, hi) in LIMITS.items():
        if not lo <= values[k] <= hi:
            raise Invalid(f"{k.replace('_', ' ').capitalize()} is {lo} to {hi}" + (" (the Labour Act asks for at least 7 days to reply)." if k == "reply_days" else "."))
    cols = ", ".join(DEFAULTS)
    async with db.session() as s, s.begin():
        await s.execute(text(f"insert into hr.discipline_policy (id, {cols}, set_by_id, updated_at) values (1, {', '.join(':' + k for k in DEFAULTS)}, :b, :t) "
                             f"on conflict (id) do update set {', '.join(f'{k}=excluded.{k}' for k in DEFAULTS)}, set_by_id=excluded.set_by_id, updated_at=excluded.updated_at"),
                        {**values, "b": ctx.employee_id, "t": clock.now()})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="discipline.policy", target="discipline_policy", status="ok", meta=values))
    return values


# ---- raising a case ----------------------------------------------------------------------------------------------------------------------------------
async def _hr_managers(s: AsyncSession, but: list[int]) -> list[int]:
    return list((await s.execute(text("select u.employee_id from hr.users u join hr.employees e on e.id=u.employee_id where u.role='hr_manager' and u.is_active "
                                      "and e.status in ('active','probation') and u.employee_id <> all(:x)"), {"x": [b for b in but if b]})).scalars())  # a NULL in the list would exclude everyone


async def _subject(s: AsyncSession, code: str) -> tuple[int, int | None, str]:
    r = (await s.execute(text("select id, manager_id, code, status from hr.employees where code=:c"), {"c": (code or "").strip().upper()})).first()
    if r is None or r[3] not in ("active", "probation"):
        raise NotFound("Employee not found")
    return r[0], r[1], r[2]


async def _create(s: AsyncSession, ctx: HRRequestContext, eid: int, source: str, status: str, allegation: str) -> int:
    now = clock.now()
    cid = (await s.execute(text("insert into hr.disciplinary_cases (employee_id, raised_by_id, source, allegation, status, created_at, updated_at) "
                                "values (:e,:r,:src,:a,:st,:n,:n) returning id"),
                           {"e": eid, "r": ctx.employee_id, "src": source, "a": crypto.encrypt(allegation), "st": status, "n": now})).scalar_one()
    await _event(s, cid, ctx.employee_id, "raised")
    return cid


async def report(ctx: HRRequestContext, employee_code: str, allegation: str) -> dict:
    """A line manager reports a direct report's conduct. HR managers are told; the manager sees only whether it is open or closed."""
    rbac.authorize(ctx, "discipline.report")
    allegation = _text(allegation, "The description")
    async with db.session() as s, s.begin():
        eid, mgr, code = await _subject(s, employee_code)
        if mgr != ctx.employee_id:
            raise NotFound("Employee not found")  # direct reports only
        cid = await _create(s, ctx, eid, "manager", "reported", allegation)
        await notifications.notify_many(s, await _hr_managers(s, [eid, ctx.employee_id]), "discipline", "Conduct report",
                                        "A line manager reported a conduct matter. Open Disciplinary cases.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.report", cid))
    return {"id": cid, "status": "reported"}


async def my_reports(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "discipline.report")
    async with db.session() as s:
        rows = (await s.execute(text("select c.id, e.code, e.full_name, c.created_at, c.status in ('decided','closed') from hr.disciplinary_cases c "
                                     "join hr.employees e on e.id=c.employee_id where c.raised_by_id=:me and c.source='manager' order by c.id desc limit 100"),
                                {"me": ctx.employee_id})).all()
    return [{"id": r[0], "employee_code": r[1], "employee_name": r[2], "created_at": r[3].isoformat(), "state": "closed" if r[4] else "open"} for r in rows]


async def open_case(ctx: HRRequestContext, employee_code: str, allegation: str) -> dict:
    rbac.authorize(ctx, "discipline.manage")
    allegation = _text(allegation, "The allegation")
    async with db.session() as s, s.begin():
        eid, _, _ = await _subject(s, employee_code)
        if eid == ctx.employee_id:
            raise NotAllowed("You cannot open a case about yourself.")
        cid = await _create(s, ctx, eid, "hr", "open", allegation)
        s.add(_audit(ctx, "discipline.open", cid))
    return {"id": cid, "status": "open"}


# ---- the file ----------------------------------------------------------------------------------------------------------------------------------------
_COLS = ("c.id, c.employee_id, c.raised_by_id, c.source, c.allegation, c.status, c.officer_id, c.charge_text, c.charge_signature_id, c.charged_at, "
         "c.reply_due_on, c.reply_text, c.replied_at, c.suspended_from, c.suspended_until, c.hearing_at, c.hearing_place, c.enquiry_report, c.outcome, "
         "c.outcome_note, c.decided_at, c.decided_by_id, c.termination_id, c.created_at, c.charge_storage_key, c.approval_id, c.appeal_due_on, c.appeal_text, "
         "c.appealed_at, c.appeal_outcome, c.appeal_note, c.appeal_decided_at, c.appeal_decided_by_id")


async def _case(s: AsyncSession, ctx: HRRequestContext, cid: int, *, lock: bool = False):
    """The case if the caller may read the file: an HR manager (not about themselves) or its assigned officer."""
    r = (await s.execute(text(f"select {_COLS} from hr.disciplinary_cases c where c.id=:i" + (" for update" if lock else "")), {"i": cid})).mappings().first()
    if r is None or r["employee_id"] == ctx.employee_id:
        raise NotFound("Case not found")
    if not (rbac.can(ctx, "discipline.manage") or (rbac.can(ctx, "discipline.enquire") and r["officer_id"] == ctx.employee_id)):
        raise NotFound("Case not found")
    return r


def _manager(ctx: HRRequestContext) -> None:
    if not rbac.can(ctx, "discipline.manage"):
        raise NotAllowed("Only an HR manager does this step.")


def _iso(v):
    return v.isoformat() if v else None


async def _names(s: AsyncSession, ids) -> dict[int, tuple[str, str]]:
    ids = [i for i in set(ids) if i]
    rows = (await s.execute(text("select id, code, full_name from hr.employees where id = any(:i)"), {"i": ids})).all() if ids else []
    return {r[0]: (r[1], r[2]) for r in rows}


def _summary(r, names) -> dict:
    return {"id": r["id"], "employee_code": names[r["employee_id"]][0], "employee_name": names[r["employee_id"]][1], "source": r["source"], "status": r["status"],
            "officer": names[r["officer_id"]][1] if r["officer_id"] else None, "reply_due_on": _iso(r["reply_due_on"]), "replied": r["replied_at"] is not None,
            "reply_overdue": bool(r["status"] == "charged" and r["replied_at"] is None and r["reply_due_on"] and r["reply_due_on"] < clock.today()),
            "suspended": bool(r["suspended_from"] and r["suspended_until"] and r["suspended_from"] <= clock.today() <= r["suspended_until"]),
            "hearing_at": _iso(r["hearing_at"]), "outcome": r["outcome"], "created_at": r["created_at"].isoformat()}


async def cases(ctx: HRRequestContext) -> list[dict]:
    """HR managers: every case except about themselves. Officers: the cases assigned to them."""
    rbac.authorize(ctx, "discipline.enquire")
    scope = "true" if rbac.can(ctx, "discipline.manage") else "c.officer_id = :me"
    async with db.session() as s:
        rows = (await s.execute(text(f"select {_COLS} from hr.disciplinary_cases c where c.employee_id <> :me and {scope} "
                                     "order by c.status in ('decided','closed'), c.id desc limit 300"), {"me": ctx.employee_id})).mappings().all()
        names = await _names(s, [x for r in rows for x in (r["employee_id"], r["officer_id"])])
    return [_summary(r, names) for r in rows]


async def case(ctx: HRRequestContext, cid: int) -> dict:
    rbac.authorize(ctx, "discipline.enquire")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid)
        ev = (await s.execute(text("select step, note, at, actor_id from hr.disciplinary_events where case_id=:c order by id"), {"c": cid})).all()
        names = await _names(s, [r["employee_id"], r["officer_id"], r["raised_by_id"], r["decided_by_id"], r["appeal_decided_by_id"], *[e[3] for e in ev]])
        term = (await s.execute(text("select status from hr.terminations where id=:i"), {"i": r["termination_id"]})).scalar() if r["termination_id"] else None
        sig = (await s.execute(text("select status, signed_at from hr.signature_requests where id=:i"), {"i": r["charge_signature_id"]})).first() if r["charge_signature_id"] else None
        ap = (await s.execute(text("select status from approval.requests where id=:i"), {"i": r["approval_id"]})).scalar() if r["approval_id"] else None
        hold = (await s.execute(text("select until_date, lifted_at from hr.increment_holds where case_id=:c order by id desc limit 1"), {"c": cid})).first()
        hearers = await _hr_managers(s, [r["employee_id"], r["decided_by_id"], r["officer_id"], r["raised_by_id"]])
        s.add(_audit(ctx, "discipline.read", cid))
    return {**_summary(r, names), "raised_by": names[r["raised_by_id"]][1], "allegation": crypto.decrypt(r["allegation"]),
            "charge_text": crypto.decrypt(r["charge_text"]), "charged_at": _iso(r["charged_at"]),
            "charge_received_at": _iso(sig[1]) if sig and sig[0] == "signed" else None,
            "reply_text": crypto.decrypt(r["reply_text"]), "replied_at": _iso(r["replied_at"]),
            "suspended_from": _iso(r["suspended_from"]), "suspended_until": _iso(r["suspended_until"]), "hearing_place": r["hearing_place"],
            "enquiry_report": crypto.decrypt(r["enquiry_report"]), "outcome_note": crypto.decrypt(r["outcome_note"]), "decided_at": _iso(r["decided_at"]),
            "decided_by": names[r["decided_by_id"]][1] if r["decided_by_id"] else None, "termination_status": term, "approval_status": ap,
            "increment_withheld_until": _iso(hold[0]) if hold and not hold[1] else None,
            "appeal_due_on": _iso(r["appeal_due_on"]), "appeal_text": crypto.decrypt(r["appeal_text"]), "appealed_at": _iso(r["appealed_at"]),
            "appeal_outcome": r["appeal_outcome"], "appeal_note": crypto.decrypt(r["appeal_note"]), "appeal_decided_at": _iso(r["appeal_decided_at"]),
            "can_hear_appeal": r["status"] == "appealed" and ctx.employee_id in hearers,
            "events": [{"step": e[0], "note": crypto.decrypt(e[1]), "at": e[2].isoformat(), "by": names[e[3]][1] if e[3] else None} for e in ev]}


# ---- steps -------------------------------------------------------------------------------------------------------------------------------------------
async def _touch(s: AsyncSession, cid: int, **cols) -> None:
    sets = ", ".join(f"{k}=:{k}" for k in cols)
    await s.execute(text(f"update hr.disciplinary_cases set {sets}, updated_at=:_now where id=:_id"), {**cols, "_now": clock.now(), "_id": cid})


async def assign(ctx: HRRequestContext, cid: int, officer_code: str) -> dict:
    rbac.authorize(ctx, "discipline.manage")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        if r["status"] in ("enquired", "decided", "closed"):
            raise Conflict(f"This case is {r['status']}.")
        o = (await s.execute(text("select e.id from hr.employees e join hr.users u on u.employee_id=e.id where e.code=:c and u.is_active "
                                  "and u.role in ('hr_executive','hr_manager') and e.status in ('active','probation')"), {"c": (officer_code or "").strip().upper()})).scalar()
        if o is None:
            raise Invalid("The enquiry officer is an active HR colleague.")
        if o in (r["employee_id"], r["raised_by_id"]):
            raise NotAllowed("The person and whoever raised the case cannot be the enquiry officer.")
        await _touch(s, cid, officer_id=o, status="open" if r["status"] == "reported" else r["status"])
        await _event(s, cid, ctx.employee_id, "officer_assigned")
        await notifications.notify(s, o, "discipline", "Enquiry officer", "You were assigned a disciplinary case. Open Disciplinary cases.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.assign", cid, {"officer_id": o}))
    return {"id": cid, "officer_id": o}


async def charge(ctx: HRRequestContext, cid: int, charge_text: str, reply_days: int | None = None) -> dict:
    """The show-cause charge: a PDF to the person, signed for receipt, with the reply window (at least the policy's)."""
    rbac.authorize(ctx, "discipline.enquire")
    body = _text(charge_text, "The charge")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        if r["status"] != "open":
            raise Conflict("A charge is issued once, on an open case." if r["status"] != "reported" else "Assign an enquiry officer first.")
        rules = await _rules(s)
        days = reply_days or rules["reply_days"]
        if not rules["reply_days"] <= days <= 30:
            raise Invalid(f"The reply window is {rules['reply_days']} to 30 days.")
        today = clock.today()
        due = today + timedelta(days=days)
        name = (await s.execute(text("select full_name from hr.employees where id=:i"), {"i": r["employee_id"]})).scalar_one()
        letter = (f"Show-cause notice\n\nDear {name}\n\n{body}\n\nYou may explain in writing by {due.isoformat()} on the My cases page. "
                  "If you do not, the enquiry will go ahead on the facts available. You may be heard at a hearing, and may bring a co-worker.\n\n"
                  f"Human Resources\n{COMPANY}")
        data = pdf.render(COMPANY, today, letter, f"D-{cid}")
        key = storage.put("discipline", data)
        try:
            sig = await signatures.request(s, "charge", cid, r["employee_id"], f"Show-cause notice (case {cid})", data)
            await _touch(s, cid, status="charged", charge_text=crypto.encrypt(body), charge_storage_key=key, charge_signature_id=sig, charged_at=clock.now(), reply_due_on=due)
            await _event(s, cid, ctx.employee_id, "charged", f"Reply by {due.isoformat()}")
            await notifications.notify(s, r["employee_id"], "discipline", "A notice for you", "Open My cases to read it and reply.", f"discipline:{cid}")
            s.add(_audit(ctx, "discipline.charge", cid, {"reply_due_on": due.isoformat()}))
        except BaseException:
            with contextlib.suppress(OSError):
                storage.delete(key)
            raise
    return {"id": cid, "status": "charged", "reply_due_on": due.isoformat(), "signature_id": sig}


async def suspend(ctx: HRRequestContext, cid: int, start: date, days: int) -> dict:
    """Suspension while the enquiry runs (HR manager). Recorded on the case only: pay during suspension is not built."""
    rbac.authorize(ctx, "discipline.manage")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        if r["status"] not in ("charged", "hearing", "enquired"):
            raise Conflict("Suspension is possible once the person is charged and until the decision.")
        cap = (await _rules(s))["suspension_max_days"]
        if not 1 <= days <= cap or start < clock.today():
            raise Invalid(f"Suspension is 1 to {cap} days, from today or later.")
        until = start + timedelta(days=days - 1)
        await _touch(s, cid, suspended_from=start, suspended_until=until)
        await _event(s, cid, ctx.employee_id, "suspended", f"{start.isoformat()} to {until.isoformat()}")
        await notifications.notify(s, r["employee_id"], "discipline", "About your case", "Open My cases.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.suspend", cid, {"from": start.isoformat(), "until": until.isoformat()}))
    return {"id": cid, "suspended_from": start.isoformat(), "suspended_until": until.isoformat()}


async def lift_suspension(ctx: HRRequestContext, cid: int) -> dict:
    rbac.authorize(ctx, "discipline.manage")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        today = clock.today()
        if not r["suspended_until"] or r["suspended_until"] < today:
            raise Conflict("There is no current or future suspension.")
        until = max(today - timedelta(days=1), r["suspended_from"] - timedelta(days=1))
        if until >= r["suspended_from"]:
            await _touch(s, cid, suspended_until=until)
        else:  # had not started yet
            await _touch(s, cid, suspended_from=None, suspended_until=None)
        await _event(s, cid, ctx.employee_id, "suspension_lifted")
        await notifications.notify(s, r["employee_id"], "discipline", "About your case", "Open My cases.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.lift_suspension", cid))
    return {"id": cid, "suspended": False}


async def schedule_hearing(ctx: HRRequestContext, cid: int, at: datetime, place: str) -> dict:
    rbac.authorize(ctx, "discipline.enquire")
    place = " ".join((place or "").split())
    if not 3 <= len(place) <= 120:
        raise Invalid("Say where the hearing is (3 to 120 characters).")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        if r["status"] not in ("charged", "hearing"):
            raise Conflict("A hearing is scheduled after the charge and before the report.")
        notice = (await _rules(s))["hearing_notice_days"]
        at = clock.local(at)
        day = at.date()
        if day < clock.today() + timedelta(days=notice):
            raise Invalid(f"Give at least {notice} days' notice of the hearing.")
        if r["replied_at"] is None and day <= r["reply_due_on"]:
            raise Invalid(f"The hearing is after the reply window ({r['reply_due_on'].isoformat()}) unless the person has replied.")
        await _touch(s, cid, status="hearing", hearing_at=at, hearing_place=place)
        await _event(s, cid, ctx.employee_id, "hearing_scheduled", f"{at:%Y-%m-%d %H:%M} at {place}")
        await notifications.notify(s, r["employee_id"], "discipline", "Hearing date", "Open My cases for the date and place.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.hearing", cid))
    return {"id": cid, "status": "hearing", "hearing_at": at.isoformat(), "hearing_place": place}


async def file_report(ctx: HRRequestContext, cid: int, report_text: str) -> dict:
    """The enquiry officer's findings, after the hearing."""
    rbac.authorize(ctx, "discipline.enquire")
    body = _text(report_text, "The report")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        if r["officer_id"] != ctx.employee_id:
            raise NotAllowed("The assigned enquiry officer files the report.")
        if r["status"] != "hearing" or r["hearing_at"] > clock.now():
            raise Conflict("The report is filed after the hearing.")
        await _touch(s, cid, status="enquired", enquiry_report=crypto.encrypt(body))
        await _event(s, cid, ctx.employee_id, "report_filed")
        await notifications.notify_many(s, await _hr_managers(s, [r["employee_id"]]), "discipline", "Enquiry report filed",
                                        "An enquiry report is ready for a decision. Open Disciplinary cases.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.report_filed", cid))
    return {"id": cid, "status": "enquired"}


async def _other_hr_manager(s: AsyncSession, but: list[int], what: str) -> int:
    o = (await _hr_managers(s, but))
    if not o:
        raise Invalid(f"No other HR manager can approve the {what}; escalate it outside the system.")
    return min(o)


def _add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]))


async def _demotion(s: AsyncSession, ctx: HRRequestContext, r, cid: int, new_designation: str | None, new_gross: int | None, effective: date | None) -> int:
    """Check a demotion and open its approval (another HR manager). It is carried out by `_on_demotion_approved`."""
    if not (new_designation and new_gross and effective):
        raise Invalid("A demotion needs the new designation, the new monthly gross and the start month.")
    if effective.day != 1:
        raise Invalid("A pay change starts on the 1st of a month.")
    e = (await s.execute(text("select e.id, e.code, e.status, e.department_id, g.title, g.level from hr.employees e join hr.designations g on g.id=e.designation_id "
                              "where e.id=:i"), {"i": r["employee_id"]})).mappings().one()
    t = (await s.execute(text("select id, title, level, gross_min, gross_max from hr.designations where lower(title)=lower(:t) and department_id=:d"),
                         {"t": new_designation.strip(), "d": e["department_id"]})).mappings().first()  # titles repeat across departments
    if t is None or t["level"] >= e["level"]:
        raise Invalid("The new designation is a lower level in the same department.")
    latest = await compensation._latest(s, e["id"])
    if latest and new_gross > latest[1]:
        raise Invalid("A demotion does not raise pay.")
    await compensation._check(s, (e["id"], e["code"], e["status"], t["gross_min"], t["gross_max"]), new_gross, effective, latest)
    approver = await _other_hr_manager(s, [r["employee_id"], ctx.employee_id], "demotion")
    payload = {"case_id": cid, "employee_code": e["code"], "from_designation": e["title"], "to_designation": t["title"], "to_designation_id": t["id"], "old_gross": latest[1] if latest else None,
               "after": latest[0].isoformat() if latest else None, "new_gross": new_gross, "effective_date": effective.isoformat()}
    req = await approvals.create(s, type_="disciplinary_demotion", payload=payload, requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=approver)
    return req.id


async def _undo(s: AsyncSession, ctx: HRRequestContext, r, cid: int) -> str | None:
    """An outcome set aside (appeal): lift the withheld increment, withdraw a demotion or dismissal still waiting. Returns a note when the
    change already took effect and HR must reverse it by hand."""
    await s.execute(text("update hr.increment_holds set lifted_at=:n where case_id=:c and lifted_at is null"), {"n": clock.now(), "c": cid})
    if not r["approval_id"]:
        return None
    st = (await s.execute(text("select status from approval.requests where id=:i for update"), {"i": r["approval_id"]})).scalar()
    if st == "pending":
        await approvals.close(s, await s.get(ApprovalRequest, r["approval_id"]), "cancelled", reason="Set aside on appeal")
        return None
    if st == "approved":
        return ("The dismissal was already approved: HR must reverse the exit by hand." if r["outcome"] == "dismissal"
                else "The demotion was already applied: HR reverses it with a pay revision and a job change.")
    return None


async def decide(ctx: HRRequestContext, cid: int, outcome: str, note: str, last_working_day: date | None = None, penalty_days: int | None = None,
                 new_designation: str | None = None, new_gross: int | None = None, effective_date: date | None = None, hold_months: int | None = None) -> dict:
    """The HR manager's decision after the report. Carried out at once where it can be:
    - withheld increment: a hold on pay rises for `hold_months` (pay revisions and promotion increments are refused meanwhile);
    - demotion: an approval to another HR manager, which then changes the designation and pay (the pay-revision rules apply);
    - dismissal: a termination another HR manager approves. Warning, censure and suspension are recorded and told to the person."""
    rbac.authorize(ctx, "discipline.manage")
    if outcome not in OUTCOMES:
        raise Invalid(f"The outcome is one of: {', '.join(OUTCOMES)}.")
    note = _text(note, "The reasons")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        prev = (await s.execute(text("select status from approval.requests where id=:i"), {"i": r["approval_id"]})).scalar() if r["approval_id"] else None
        again = r["status"] == "decided" and r["outcome"] in ("dismissal", "demotion") and prev in ("rejected", "expired", "cancelled") and not r["appeal_outcome"]
        if r["status"] != "enquired" and not again:
            raise Conflict("The decision follows the enquiry report." if r["status"] not in ("decided", "appealed") else "This case is decided.")
        if ctx.employee_id == r["officer_id"]:
            raise NotAllowed("The enquiry officer does not decide the case.")
        rules = await _rules(s)
        detail, tid, approval, today = None, None, None, clock.today()
        if outcome == "suspension":
            if not penalty_days or not 1 <= penalty_days <= rules["penalty_suspension_max_days"]:
                raise Invalid(f"Suspension as a penalty is 1 to {rules['penalty_suspension_max_days']} days.")
            detail = f"{penalty_days} days"
        elif outcome == "withheld_increment":
            if not hold_months or not 1 <= hold_months <= rules["increment_hold_max_months"]:
                raise Invalid(f"An increment is withheld for 1 to {rules['increment_hold_max_months']} months.")
            until = _add_months(today, hold_months) - timedelta(days=1)
            await s.execute(text("insert into hr.increment_holds (employee_id, case_id, from_date, until_date) values (:e,:c,:f,:u)"),
                            {"e": r["employee_id"], "c": cid, "f": today, "u": until})
            detail = f"until {until.isoformat()}"
        elif outcome == "demotion":
            approval = await _demotion(s, ctx, r, cid, new_designation, new_gross, effective_date)
            detail = f"to {new_designation.strip()} from {effective_date.isoformat()}, waiting for another HR manager"
        elif outcome == "dismissal":
            if last_working_day is None:
                raise Invalid("Give the last working day for a dismissal.")
            tid, approval = await terminations.from_discipline(s, ctx, r["employee_id"], cid, last_working_day)
            detail = f"Termination request {tid}, waiting for another HR manager"
        shown = note + {"suspension": f"\n\nSuspension: {penalty_days} days.", "withheld_increment": f"\n\nIncrement withheld {detail}.",
                        "demotion": f"\n\nDemotion to {(new_designation or '').strip()} from {effective_date.isoformat() if effective_date else ''}, once approved."}.get(outcome, "")
        await _touch(s, cid, status="decided", outcome=outcome, outcome_note=crypto.encrypt(shown), decided_at=clock.now(), decided_by_id=ctx.employee_id,
                     termination_id=tid if outcome == "dismissal" else r["termination_id"], approval_id=approval,
                     appeal_due_on=today + timedelta(days=rules["appeal_days"]) if outcome != "no_action" else None)
        await _event(s, cid, ctx.employee_id, "decided", f"{outcome}" + (f": {detail}" if detail else ""))
        await notifications.notify(s, r["employee_id"], "discipline", "Your case was decided", "Open My cases.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.decide", cid, {"outcome": outcome, "termination_id": tid, "approval_id": approval}))
    return {"id": cid, "status": "decided", "outcome": outcome, "termination_id": tid, "approval_id": approval}


# ---- appeals -----------------------------------------------------------------------------------------------------------------------------------------
async def appeal(ctx: HRRequestContext, cid: int, grounds: str) -> dict:
    """The person appeals a decision once, within `appeal_days`. HR managers who took no part in the case hear it."""
    rbac.authorize(ctx, "discipline.self")
    grounds = _text(grounds, "Your grounds")
    async with db.session() as s, s.begin():
        r = (await s.execute(text(f"select {_COLS} from hr.disciplinary_cases c where c.id=:i and c.employee_id=:me for update"),
                             {"i": cid, "me": ctx.employee_id})).mappings().first()
        if r is None or r["charged_at"] is None:
            raise NotFound("Case not found")
        if r["status"] != "decided" or r["outcome"] == "no_action" or r["appealed_at"] is not None:
            raise Conflict("An appeal is made once, against a decision with an outcome.")
        if r["appeal_due_on"] is None or clock.today() > r["appeal_due_on"]:
            raise Conflict(f"The appeal window ended on {r['appeal_due_on'].isoformat() if r['appeal_due_on'] else 'the decision day'}.")
        await _touch(s, cid, status="appealed", appeal_text=crypto.encrypt(grounds), appealed_at=clock.now())
        await _event(s, cid, ctx.employee_id, "appealed")
        hearers = await _hr_managers(s, [r["employee_id"], r["decided_by_id"], r["officer_id"], r["raised_by_id"]])
        await notifications.notify_many(s, hearers or await _hr_managers(s, [r["employee_id"]]), "discipline", "Appeal received",
                                        "A disciplinary decision was appealed. Open Disciplinary cases." + ("" if hearers else " Nobody uninvolved can hear it: arrange it outside the system."),
                                        f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.appeal", cid))
    return {"id": cid, "status": "appealed"}


async def decide_appeal(ctx: HRRequestContext, cid: int, result: str, note: str, new_outcome: str | None = None) -> dict:
    """An HR manager who took no part in the case (not the decider, officer or whoever raised it) upholds, reduces or overturns the decision.
    Reducing or overturning lifts a withheld increment and withdraws a demotion or dismissal still waiting for approval."""
    rbac.authorize(ctx, "discipline.manage")
    if result not in ("upheld", "reduced", "overturned"):
        raise Invalid("The appeal is upheld, reduced or overturned.")
    note = _text(note, "The reasons")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        if r["status"] != "appealed":
            raise Conflict("This case is not under appeal.")
        if ctx.employee_id in (r["decided_by_id"], r["officer_id"], r["raised_by_id"]):
            raise NotAllowed("Someone who took part in the case does not hear the appeal.")
        outcome = {"upheld": r["outcome"], "overturned": "no_action"}.get(result, new_outcome)
        if result == "reduced" and (outcome not in REDUCED_TO or SEVERITY[outcome] >= SEVERITY[r["outcome"]]):
            raise Invalid(f"Reduce to a lighter outcome: {', '.join(o for o in REDUCED_TO if SEVERITY[o] < SEVERITY[r['outcome']]) or 'none is lighter'}.")
        manual = await _undo(s, ctx, r, cid) if result != "upheld" else None
        shown = crypto.decrypt(r["outcome_note"]) or ""
        if result != "upheld":  # keep the first decision as the record, but say plainly that it no longer applies
            shown += f"\n\nChanged on appeal to {outcome.replace('_', ' ')}: the decision above no longer applies."
        await _touch(s, cid, status="decided", outcome=outcome, outcome_note=crypto.encrypt(shown), appeal_outcome=result, appeal_note=crypto.encrypt(note), appeal_decided_at=clock.now(),
                     appeal_decided_by_id=ctx.employee_id)
        await _event(s, cid, ctx.employee_id, "appeal_decided", f"{result}" + (f" to {outcome}" if result == "reduced" else "") + (f". {manual}" if manual else ""))
        await notifications.notify(s, r["employee_id"], "discipline", "Your appeal was decided", "Open My cases.", f"discipline:{cid}")
        if manual:
            await notifications.notify_many(s, await _hr_managers(s, [r["employee_id"]]), "discipline", "Action needed after an appeal", manual, f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.appeal_decided", cid, {"result": result, "outcome": outcome}))
    return {"id": cid, "status": "decided", "appeal_outcome": result, "outcome": outcome, "manual_step": manual}


async def close(ctx: HRRequestContext, cid: int, reason: str) -> dict:
    """Close with no action before a decision (for example, a report that does not hold up)."""
    rbac.authorize(ctx, "discipline.manage")
    reason = _text(reason, "The reason")
    async with db.session() as s, s.begin():
        r = await _case(s, ctx, cid, lock=True)
        if r["status"] in ("decided", "appealed", "closed"):
            raise Conflict(f"This case is {r['status']}.")
        today = clock.today()
        cols = {"status": "closed", "outcome": "no_action", "outcome_note": crypto.encrypt(reason), "decided_at": clock.now(), "decided_by_id": ctx.employee_id}
        if r["suspended_until"] and r["suspended_until"] >= today:  # a suspension ends with the case
            cols |= {"suspended_until": today - timedelta(days=1)} if r["suspended_from"] < today else {"suspended_from": None, "suspended_until": None}
        await _touch(s, cid, **cols)
        await signatures.cancel(s, "charge", cid)
        await _event(s, cid, ctx.employee_id, "closed", reason)
        if r["charged_at"]:  # the person knows of the case only once charged
            await notifications.notify(s, r["employee_id"], "discipline", "Your case was closed", "Open My cases.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.close", cid))
    return {"id": cid, "status": "closed"}


# ---- the person's own view ---------------------------------------------------------------------------------------------------------------------------
async def mine(ctx: HRRequestContext) -> list[dict]:
    """The person's own cases once charged: the charge, their reply, the hearing, any suspension and the outcome. Never the allegation as
    reported, who reported it, the enquiry report or the timeline."""
    rbac.authorize(ctx, "discipline.self")
    async with db.session() as s:
        rows = (await s.execute(text(f"select {_COLS}, (select status from hr.signature_requests g where g.id=c.charge_signature_id) sig_status from hr.disciplinary_cases c "
                                     "where c.employee_id=:me and c.charged_at is not null order by c.id desc"), {"me": ctx.employee_id})).all()
    out = []
    for x in rows:
        r = dict(x._mapping)
        done = r["status"] in ("decided", "closed", "appealed")
        out.append({"id": r["id"], "status": "closed" if done else "open", "charge_text": crypto.decrypt(r["charge_text"]), "charged_at": _iso(r["charged_at"]),
                    "charge_signature_id": r["charge_signature_id"], "charge_signature_status": r["sig_status"], "reply_due_on": _iso(r["reply_due_on"]),
                    "reply_text": crypto.decrypt(r["reply_text"]), "replied_at": _iso(r["replied_at"]),
                    "can_reply": r["status"] in ("charged", "hearing") and r["replied_at"] is None,
                    "suspended_from": _iso(r["suspended_from"]), "suspended_until": _iso(r["suspended_until"]),
                    "hearing_at": _iso(r["hearing_at"]), "hearing_place": r["hearing_place"],
                    "outcome": r["outcome"] if done else None, "outcome_note": crypto.decrypt(r["outcome_note"]) if done else None,
                    "decided_at": _iso(r["decided_at"]) if done else None,
                    "appeal_due_on": _iso(r["appeal_due_on"]) if done else None, "appeal_text": crypto.decrypt(r["appeal_text"]), "appealed_at": _iso(r["appealed_at"]),
                    "can_appeal": r["status"] == "decided" and r["outcome"] != "no_action" and r["appealed_at"] is None and bool(r["appeal_due_on"])
                    and clock.today() <= r["appeal_due_on"],
                    "appeal_outcome": r["appeal_outcome"], "appeal_note": crypto.decrypt(r["appeal_note"])})
    return out


async def reply(ctx: HRRequestContext, cid: int, reply_text: str) -> dict:
    """The person's written explanation, once. A late reply is still taken (the timeline shows it was late)."""
    rbac.authorize(ctx, "discipline.self")
    body = _text(reply_text, "Your reply")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select status, replied_at, reply_due_on, officer_id from hr.disciplinary_cases where id=:i and employee_id=:me for update"),
                             {"i": cid, "me": ctx.employee_id})).first()
        if r is None or r[0] in ("reported", "open"):
            raise NotFound("Case not found")
        if r[0] not in ("charged", "hearing") or r[1] is not None:
            raise Conflict("A reply is given once, before the enquiry report.")
        late = clock.today() > r[2]
        await _touch(s, cid, reply_text=crypto.encrypt(body), replied_at=clock.now())
        await _event(s, cid, ctx.employee_id, "replied", "after the reply window" if late else None)
        await notifications.notify_many(s, [r[3], *await _hr_managers(s, [ctx.employee_id])], "discipline", "Reply received",
                                        "A reply to a show-cause notice arrived. Open Disciplinary cases.", f"discipline:{cid}")
        s.add(_audit(ctx, "discipline.reply", cid, {"late": late}))
    return {"id": cid, "replied": True, "late": late}


async def charge_file(ctx: HRRequestContext, cid: int) -> tuple[bytes, int]:
    """The show-cause PDF: the person's own, or the file's readers (audited)."""
    async with db.session() as s, s.begin():
        own = (await s.execute(text("select charge_storage_key from hr.disciplinary_cases where id=:i and employee_id=:me"), {"i": cid, "me": ctx.employee_id})).first()
        if own is not None:
            rbac.authorize(ctx, "discipline.self")
            key = own[0]
        else:
            rbac.authorize(ctx, "discipline.enquire")
            key = (await _case(s, ctx, cid))["charge_storage_key"]
            s.add(_audit(ctx, "discipline.download", cid))
    if not key:
        raise NotFound("No notice for this case")
    return storage.get(key), cid


# ---- e-signature subject: charge (receipt of the show-cause notice) --------------------------------------------------------------------------------
async def _charge_bytes(s: AsyncSession, cid: int) -> bytes:
    key = (await s.execute(text("select charge_storage_key from hr.disciplinary_cases where id=:i"), {"i": cid})).scalar()
    if not key:
        raise NotFound("No notice for this case")
    return storage.get(key)


async def _received(s: AsyncSession, sig: dict) -> None:
    await _event(s, sig["subject_id"], sig["employee_id"], "charge_received")


signatures.register("charge", signatures.Subject(file=_charge_bytes, on_signed=_received))


# ---- approval handler: disciplinary_demotion ----------------------------------------------------------------------------------------------------------
async def _on_demotion_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    c = (await s.execute(text("select employee_id, status, outcome, approval_id from hr.disciplinary_cases where id=:i for update"), {"i": p["case_id"]})).first()
    if c is None or (c[1], c[2], c[3]) != ("decided", "demotion", req.id):
        raise Conflict("The case no longer decides this demotion (it was appealed or decided again).")
    if approver_id == c[0]:
        raise NotAllowed("You cannot approve your own demotion.")
    e = (await s.execute(text("select e.id, e.code, e.status, e.designation_id, g.title, e.manager_id from hr.employees e join hr.designations g on g.id=e.designation_id "
                              "where e.id=:i for update of e"), {"i": c[0]})).mappings().one()
    if e["title"] != p["from_designation"]:
        raise Conflict(f"{e['code']}'s designation changed since the decision; decide again.")
    t = (await s.execute(text("select id, gross_min, gross_max from hr.designations where id=:i"), {"i": p["to_designation_id"]})).first()
    if t is None:
        raise Conflict("The new designation no longer exists; decide again.")
    latest = await compensation._latest(s, e["id"])
    if (latest[0].isoformat() if latest else None, latest[1] if latest else None) != (p.get("after"), p["old_gross"]):
        raise Conflict("The pay changed since the decision; decide again.")
    eff = date.fromisoformat(p["effective_date"])
    try:
        await compensation._check(s, (e["id"], e["code"], e["status"], t[1], t[2]), p["new_gross"], eff, latest)
    except Invalid as exc:
        raise Conflict(f"{exc} Nothing was changed; decide again.") from None
    basic, house, medical, conveyance = pay_rules.split_gross(p["new_gross"], (await pay_policy.current(s))[1].salary_structure)
    await history.record(s, e["id"], eff, "demotion", {"designation_id": t[0]})
    pay = {"b": basic, "h": house, "m": medical, "c": conveyance, "g": p["new_gross"], "d": eff, "i": e["id"]}
    if latest is None:  # no pay row yet: same as compensation.py
        await s.execute(text("insert into hr.salary_structures (employee_id, basic, house_rent, medical, conveyance, gross, effective_from) values (:i,:b,:h,:m,:c,:g,:d)"), pay)
    else:
        await s.execute(text("update hr.salary_structures set basic=:b, house_rent=:h, medical=:m, conveyance=:c, gross=:g, effective_from=:d where employee_id=:i"), pay)
    await s.execute(text("insert into hr.salary_history (employee_id, effective_date, old_gross, new_gross, reason) values (:i,:d,:o,:n,:r)"),
                    {"i": e["id"], "d": eff, "o": p["old_gross"], "n": p["new_gross"], "r": f"Demotion (disciplinary case {p['case_id']})"})
    await s.execute(text("insert into hr.employment_history (employee_id, event_type, effective_date, from_designation_id, to_designation_id, note) "
                         "values (:i,'demotion',:d,:f,:t,:n)"), {"i": e["id"], "d": eff, "f": e["designation_id"], "t": t[0], "n": f"Demoted to {p['to_designation']}"})
    await _event(s, p["case_id"], approver_id, "demotion_applied", f"from {eff.isoformat()}")
    await notifications.notify(s, e["id"], "discipline", "About your case", "Open My cases.", f"discipline:{p['case_id']}")


async def _on_demotion_closed(s: AsyncSession, req, status: str) -> None:
    await _event(s, req.payload["case_id"], None, "demotion_not_done", status)
    await notifications.notify(s, req.requested_by_id, "discipline", f"Demotion {status}", "The HR manager may decide the case again.", f"discipline:{req.payload['case_id']}")


async def _describe_demotion(s: AsyncSession, req) -> dict:
    p = req.payload
    name = (await s.execute(text("select full_name from hr.employees where code=:c"), {"c": p["employee_code"]})).scalar()
    return {"employee_code": p["employee_code"], "employee_name": name, "change": f"{p['from_designation']} to {p['to_designation']}",
            "current_gross": p["old_gross"], "new_gross": p["new_gross"], "effective_date": p["effective_date"],
            "note": f"Decided in disciplinary case {p['case_id']} (the case file is with the HR managers). Approving changes the designation and pay."}


approvals.register("disciplinary_demotion", Handler(on_approved=_on_demotion_approved, on_closed=_on_demotion_closed, describe=_describe_demotion))
