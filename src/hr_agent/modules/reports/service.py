"""Reports (S5): run a library or builder report, save it (private, or shared with one role), export it, and schedule exports.

Rules:
- Whoever runs, exports, downloads or schedules is checked with their own current role at that moment (a shared report shows each person
  only what they may see; a schedule runs as its owner and pauses itself when the owner may no longer run it).
- Files are stored encrypted (`core/storage.py`, area `reports`), only their owner downloads them (audited, `no-store`), and they are removed
  after `EXPORT_DAYS`. Nothing is emailed: a schedule leaves an in-app notice.
- The assistant has no tool here (it already queries the aggregate views through `analytics`); person-level reports never reach it.
"""
import json
import logging
import re
from datetime import date, datetime, time, timedelta

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac, storage
from hr_agent.core.config import settings
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.modules.analytics import catalog
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.reports import builder, exports
from hr_agent.modules.reports.library import REPORTS, Report

log = logging.getLogger(__name__)
EXPORT_DAYS = 30
MAX_PEOPLE_ROWS = 5000
ROLE_NAMES = {"hr_executive": "HR executives", "hr_manager": "HR managers", "payroll_officer": "Payroll officers"}
SHARE_ROLES = tuple(r for r in rbac.ROLES if "analytics.query" in rbac.PERMISSIONS.get(r, set()))


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


def _report(key: str | None) -> Report | None:
    if key is None:
        return None
    r = REPORTS.get(key)
    if r is None:
        raise NotFound("No such report in the library")
    return r


def _params(r: Report, spec: dict) -> dict:
    """Person-level options: year (2000 to next year) and month (1 to 12), defaulting to the current month."""
    today, out = clock.today(), {}
    for p in r.params:
        v = spec.get(p, today.year if p == "year" else today.month)
        lo, hi = (2000, today.year + 1) if p == "year" else (1, 12)
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            raise Invalid(f"{p} must be a whole number from {lo} to {hi}.")
        out[p] = v
    return out


def check(ctx: HRRequestContext, key: str | None, spec: dict) -> tuple[str, dict]:
    """May `ctx` run this report? Returns (title, the normalised spec). Raises Forbidden, NotFound or Invalid; runs nothing."""
    rbac.authorize(ctx, "analytics.query")
    r = _report(key)
    if r is not None and r.people is not None:
        rbac.authorize(ctx, r.permission)
        return r.title, _params(r, spec or {})
    spec = spec or (r.spec if r else {})
    view = spec.get("view") if isinstance(spec, dict) else None
    if view in catalog.VIEWS and view not in catalog.allowed_views(ctx):
        raise Forbidden(f"Your role may not read {view}.")
    if r is not None and view != r.spec["view"]:
        raise Invalid(f"{r.title} reads {r.spec['view']}.")
    _, about = builder.to_sql(ctx, spec)
    return (r.title if r else f"Custom report: {about.split('.')[0]}"), spec


async def _run(ctx: HRRequestContext, key: str | None, spec: dict) -> dict:
    title, spec = check(ctx, key, spec)
    r = _report(key)
    if r is not None and r.people is not None:
        out = await r.people(ctx, spec)
        rows = out["rows"]
        return {"title": title, "columns": out["columns"], "rows": rows[:MAX_PEOPLE_ROWS], "truncated": len(rows) > MAX_PEOPLE_ROWS, "people": True, "spec": spec}
    out = await builder.run(ctx, spec)
    return {"title": title, "columns": out["columns"], "rows": out["rows"], "truncated": out["truncated"], "people": False, "spec": spec}


# ---- the library and running ---------------------------------------------------------------------------------------------------------------
def library(ctx: HRRequestContext) -> list[dict]:
    """The reports the caller may run, with what each starts from."""
    rbac.authorize(ctx, "analytics.query")
    views = catalog.allowed_views(ctx)
    return [{"key": r.key, "title": r.title, "description": r.description, "people": r.people is not None, "params": list(r.params),
             "spec": r.spec or None} for r in REPORTS.values()
            if (rbac.can(ctx, r.permission) if r.people else r.spec["view"] in views)]


async def run(ctx: HRRequestContext, key: str | None, spec: dict) -> dict:
    out = await _run(ctx, key, spec)
    return {k: out[k] for k in ("title", "columns", "rows", "truncated", "people")}


# ---- files ---------------------------------------------------------------------------------------------------------------------------------
def _name(title: str, fmt: str, when) -> str:
    return f"{re.sub(r'[^A-Za-z0-9]+', '-', title).strip('-').lower()[:60]}-{when:%Y%m%d-%H%M}.{fmt}"


async def _export(ctx: HRRequestContext, key: str | None, spec: dict, fmt: str, schedule_id: int | None = None) -> dict:
    if fmt not in exports.FORMATS:
        raise Invalid(f"Format is one of: {', '.join(exports.FORMATS)}.")
    out = await _run(ctx, key, spec)
    now = clock.now()
    blob = exports.render(fmt, out["title"], out["columns"], out["rows"], now)
    skey = storage.put("reports", blob)
    try:
        async with db.session() as s, s.begin():
            eid = (await s.execute(text("insert into hr.report_exports (user_id, title, report_key, spec, format, storage_key, rows, schedule_id, created_at) "
                                        "values (:u,:t,:k,cast(:s as jsonb),:f,:sk,:n,:sc,:c) returning id"),
                                   {"u": int(ctx.user_id), "t": out["title"][:160], "k": key, "s": _json(out["spec"]), "f": fmt, "sk": skey, "n": len(out["rows"]),
                                    "sc": schedule_id, "c": now})).scalar_one()
            s.add(_audit(ctx, "report.export", f"report_export:{eid}", {"report": key or "custom", "format": fmt, "rows": len(out["rows"]), "people": out["people"],
                                                                        "schedule_id": schedule_id}))
    except Exception:
        storage.delete(skey)  # no orphan file without its row
        raise
    return {"id": eid, "title": out["title"], "format": fmt, "rows": len(out["rows"]), "truncated": out["truncated"], "created_at": now.isoformat(),
            "file_name": _name(out["title"], fmt, now)}


def _json(v) -> str:
    return json.dumps(v, default=str)


async def export(ctx: HRRequestContext, key: str | None, spec: dict, fmt: str) -> dict:
    return await _export(ctx, key, spec, fmt)


async def my_exports(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "analytics.query")
    async with db.session() as s:
        rows = (await s.execute(text("select x.id, x.title, x.format, x.rows, x.created_at, x.schedule_id from hr.report_exports x where x.user_id=:u "
                                     "order by x.created_at desc, x.id desc limit 100"), {"u": int(ctx.user_id)})).all()
    return [{"id": r[0], "title": r[1], "format": r[2], "rows": r[3], "created_at": r[4].isoformat(), "scheduled": r[5] is not None,
             "file_name": _name(r[1], r[2], r[4])} for r in rows]


async def download(ctx: HRRequestContext, export_id: int) -> tuple[bytes, str, str]:
    """(bytes, media type, file name). Only the owner, and only while they may still run what made it (checked again now). Audited."""
    rbac.authorize(ctx, "analytics.query")
    async with db.session() as s:
        r = (await s.execute(text("select title, report_key, spec, format, storage_key, created_at from hr.report_exports where id=:i and user_id=:u"),
                             {"i": export_id, "u": int(ctx.user_id)})).first()
    if r is None:
        raise NotFound("Export not found")  # someone else's file looks the same as a missing one
    check(ctx, r[1], r[2])
    async with db.session() as s, s.begin():
        s.add(_audit(ctx, "report.download", f"report_export:{export_id}"))
    return storage.get(r[4]), exports.FORMATS[r[3]], _name(r[0], r[3], r[5])


# ---- saved reports -------------------------------------------------------------------------------------------------------------------------
def _role_ctx(role: str) -> HRRequestContext:
    return HRRequestContext(tenant_id=settings.TENANT_ID, user_id="0", employee_id=0, role=role, department_id=None, email="")


def _share_role(key: str | None, spec: dict, role: str | None) -> str | None:
    if role is None:
        return None
    if role not in SHARE_ROLES:
        raise Invalid(f"Share with one of: {', '.join(SHARE_ROLES)}.")
    try:
        check(_role_ctx(role), key, spec)
    except (Forbidden, Invalid):
        raise Invalid(f"{ROLE_NAMES.get(role, role)} may not run this report, so it cannot be shared with them.") from None
    return role


async def saved(ctx: HRRequestContext) -> list[dict]:
    """The caller's own saved reports and those shared with their role. Whether each can run is for the caller's role now."""
    rbac.authorize(ctx, "analytics.query")
    async with db.session() as s:
        rows = (await s.execute(text("select r.id, r.name, r.report_key, r.spec, r.shared_role, r.owner_user_id, e.full_name, r.updated_at, "
                                     "(select x.id from hr.report_schedules x where x.saved_report_id=r.id and x.owner_user_id=:u) "
                                     "from hr.saved_reports r join hr.users u on u.id=r.owner_user_id left join hr.employees e on e.id=u.employee_id "
                                     "where r.owner_user_id=:u or r.shared_role=:role order by r.name"), {"u": int(ctx.user_id), "role": ctx.role})).all()
    out = []
    for r in rows:
        try:
            check(ctx, r[2], r[3])
            runnable = True
        except (DomainError, Forbidden):
            runnable = False
        out.append({"id": r[0], "name": r[1], "report_key": r[2], "spec": r[3], "shared_role": r[4], "mine": r[5] == int(ctx.user_id),
                    "owner": r[6], "updated_at": r[7].isoformat(), "runnable": runnable, "schedule_id": r[8]})
    return out


async def _visible_saved(s, ctx: HRRequestContext, sid: int, *, owner: bool = False):
    r = (await s.execute(text("select id, name, report_key, spec, shared_role, owner_user_id from hr.saved_reports where id=:i "
                              "and (owner_user_id=:u or (:any and shared_role=:role)) for update"),
                         {"i": sid, "u": int(ctx.user_id), "any": not owner, "role": ctx.role})).first()
    if r is None:
        raise NotFound("Saved report not found")
    return r


async def save(ctx: HRRequestContext, name: str, key: str | None, spec: dict, shared_role: str | None = None, saved_id: int | None = None) -> dict:
    """Create (or, by its owner, change) a saved report. The definition is checked for the owner now; sharing checks the role can run it."""
    name = (name or "").strip()
    if not 2 <= len(name) <= 120:
        raise Invalid("Give the report a name of 2 to 120 characters.")
    _, spec = check(ctx, key, spec)
    role = _share_role(key, spec, shared_role)
    now = clock.now()
    async with db.session() as s, s.begin():
        if saved_id is None:
            sid = (await s.execute(text("insert into hr.saved_reports (owner_user_id, name, report_key, spec, shared_role, created_at, updated_at) "
                                        "values (:u,:n,:k,cast(:s as jsonb),:r,:t,:t) returning id"),
                                   {"u": int(ctx.user_id), "n": name, "k": key, "s": _json(spec), "r": role, "t": now})).scalar_one()
        else:
            sid = (await _visible_saved(s, ctx, saved_id, owner=True))[0]
            await s.execute(text("update hr.saved_reports set name=:n, report_key=:k, spec=cast(:s as jsonb), shared_role=:r, updated_at=:t where id=:i"),
                            {"n": name, "k": key, "s": _json(spec), "r": role, "t": now, "i": sid})
        s.add(_audit(ctx, "report.save", f"saved_report:{sid}", {"report": key or "custom", "shared_role": role}))
    return {"id": sid, "name": name, "shared_role": role}


async def delete_saved(ctx: HRRequestContext, saved_id: int) -> dict:
    rbac.authorize(ctx, "analytics.query")
    async with db.session() as s, s.begin():
        sid = (await _visible_saved(s, ctx, saved_id, owner=True))[0]
        await s.execute(text("delete from hr.saved_reports where id=:i"), {"i": sid})  # its schedules go with it (other people's too)
        s.add(_audit(ctx, "report.delete", f"saved_report:{sid}"))
    return {"id": sid, "deleted": True}


# ---- schedules -----------------------------------------------------------------------------------------------------------------------------
def next_run(frequency: str, day: int, after: date) -> date:
    """The first day after `after` that the schedule runs: weekday `day` (0 Monday) or day-of-month `day` (1 to 28)."""
    if frequency == "weekly":
        return after + timedelta(days=(day - after.weekday() - 1) % 7 + 1)
    first = after.replace(day=day)
    if first > after:
        return first
    y, m = (after.year + 1, 1) if after.month == 12 else (after.year, after.month + 1)
    return date(y, m, day)


async def schedule(ctx: HRRequestContext, saved_id: int, frequency: str, day: int, fmt: str) -> dict:
    """Export a saved report (own or shared with the caller's role) on a schedule, as the caller. One schedule per report and person."""
    if frequency not in ("weekly", "monthly"):
        raise Invalid("Frequency is weekly or monthly.")
    if isinstance(day, bool) or not isinstance(day, int) or not (0 <= day <= 6 if frequency == "weekly" else 1 <= day <= 28):
        raise Invalid("Day is 0 (Monday) to 6 (Sunday) for weekly, 1 to 28 for monthly.")
    if fmt not in exports.FORMATS:
        raise Invalid(f"Format is one of: {', '.join(exports.FORMATS)}.")
    rbac.authorize(ctx, "analytics.query")
    nxt = next_run(frequency, day, clock.today())
    async with db.session() as s, s.begin():
        r = await _visible_saved(s, ctx, saved_id)
        check(ctx, r[2], r[3])
        if (await s.execute(text("select 1 from hr.report_schedules where saved_report_id=:r and owner_user_id=:u"), {"r": r[0], "u": int(ctx.user_id)})).first():
            raise Conflict("You already schedule this report; change or remove that schedule.")
        xid = (await s.execute(text("insert into hr.report_schedules (saved_report_id, owner_user_id, frequency, day, format, next_run_on, active, created_at) "
                                    "values (:r,:u,:f,:d,:fmt,:n,true,:t) returning id"),
                               {"r": r[0], "u": int(ctx.user_id), "f": frequency, "d": day, "fmt": fmt, "n": nxt, "t": clock.now()})).scalar_one()
        s.add(_audit(ctx, "report.schedule", f"report_schedule:{xid}", {"saved_report_id": r[0], "frequency": frequency, "day": day, "format": fmt}))
    return {"id": xid, "next_run_on": nxt.isoformat()}


async def schedules(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "analytics.query")
    async with db.session() as s:
        rows = (await s.execute(text("select x.id, x.saved_report_id, r.name, x.frequency, x.day, x.format, x.next_run_on, x.active, x.last_run_at, x.last_status "
                                     "from hr.report_schedules x join hr.saved_reports r on r.id=x.saved_report_id where x.owner_user_id=:u order by r.name"),
                                {"u": int(ctx.user_id)})).all()
    return [{"id": r[0], "saved_report_id": r[1], "name": r[2], "frequency": r[3], "day": r[4], "format": r[5], "next_run_on": r[6].isoformat(),
             "active": r[7], "last_run_at": r[8].isoformat() if r[8] else None, "last_status": r[9]} for r in rows]


async def set_schedule(ctx: HRRequestContext, schedule_id: int, active: bool | None = None, remove: bool = False) -> dict:
    """Pause, resume or remove one's own schedule. Resuming checks the report can still be run and sets the next date from today."""
    rbac.authorize(ctx, "analytics.query")
    async with db.session() as s, s.begin():
        x = (await s.execute(text("select x.id, x.frequency, x.day, r.report_key, r.spec from hr.report_schedules x join hr.saved_reports r on r.id=x.saved_report_id "
                                  "where x.id=:i and x.owner_user_id=:u for update of x"), {"i": schedule_id, "u": int(ctx.user_id)})).first()
        if x is None:
            raise NotFound("Schedule not found")
        if remove:
            await s.execute(text("delete from hr.report_schedules where id=:i"), {"i": x[0]})
        elif active is not None:
            if active:
                check(ctx, x[3], x[4])
            await s.execute(text("update hr.report_schedules set active=:a, next_run_on=:n, last_status=case when :a then null else last_status end where id=:i"),
                            {"a": active, "n": next_run(x[1], x[2], clock.today()), "i": x[0]})
        s.add(_audit(ctx, "report.schedule_change", f"report_schedule:{x[0]}", {"active": active, "removed": remove}))
    return {"id": x[0], "removed": remove, "active": None if remove else active}


async def run_due(today: date | None = None) -> dict:
    """Scheduled (daily): export every active schedule due today or before, each as its owner's current role. A schedule whose owner may no
    longer run it (role changed, user inactive, report unshared) is paused, and the owner told why. Then old files are removed."""
    today = today or clock.today()
    async with db.session() as s:
        due = (await s.execute(text("select x.id, x.owner_user_id, x.frequency, x.day, x.format, r.id, r.name, r.report_key, r.spec, r.owner_user_id, r.shared_role, "
                                    "u.employee_id, u.email, u.role, u.is_active, e.department_id from hr.report_schedules x "
                                    "join hr.saved_reports r on r.id=x.saved_report_id join hr.users u on u.id=x.owner_user_id "
                                    "left join hr.employees e on e.id=u.employee_id where x.active and x.next_run_on <= :d order by x.id"), {"d": today})).all()
    done = paused = failed = 0
    for x in due:
        ctx = HRRequestContext(tenant_id=settings.TENANT_ID, user_id=str(x[1]), employee_id=x[11], role=x[13], department_id=x[15], email=x[12] or "")
        status, active = "ok", True
        try:
            if not x[14] or (x[9] != x[1] and x[10] != x[13]):
                raise Forbidden("The report is no longer shared with your role, or your login is inactive.")
            out = await _export(ctx, x[7], x[8], x[4], schedule_id=x[0])
            done += 1
            note = (f"{x[6]} is ready", f"{out['rows']} rows, {x[4].upper()}. Download it from Reports, My files, within {EXPORT_DAYS} days.")
        except (Forbidden, NotFound, Invalid) as exc:
            status, active, paused = f"Paused: {exc}"[:120], False, paused + 1
            note = (f"{x[6]}: schedule paused", "You may no longer run this report, so its schedule was paused. Open Reports to check it.")
        except Exception:  # a bug or an outage: try again next time, never expose the cause
            log.exception("report schedule %s failed", x[0])
            status, failed = "Failed; will try again next time", failed + 1
            note = None
        async with db.session() as s, s.begin():
            await s.execute(text("update hr.report_schedules set last_run_at=:n, last_status=:st, active=:a, next_run_on=:nx where id=:i"),
                            {"n": clock.now(), "st": status, "a": active, "nx": next_run(x[2], x[3], today), "i": x[0]})
            if note and x[11]:
                await notifications.notify(s, x[11], "report", note[0][:120], note[1], f"report_schedule:{x[0]}")
    return {"due": len(due), "done": done, "paused": paused, "failed": failed, "purged": await purge(today)}


async def purge(today: date | None = None) -> int:
    """Remove files older than EXPORT_DAYS (the stored blob, then the row)."""
    cutoff = clock.local(datetime.combine((today or clock.today()) - timedelta(days=EXPORT_DAYS), time.min))
    async with db.session() as s, s.begin():
        rows = (await s.execute(text("delete from hr.report_exports where created_at < :c returning storage_key"), {"c": cutoff})).scalars().all()
    for k in rows:
        storage.delete(k)
    return len(rows)
